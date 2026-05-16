const ProtocolAdapter = require('./protocol_adapter');

/**
 * HL7 v2.x 报警消息解析器
 * 支持解析监护仪输出的 HL7 v2.x ORU（观察结果应答）消息
 *
 * HL7 v2.x 消息段示例：
 * MSH|^~\&|METALINK|ICU01|||20240115120000||ORU^R01|MSG001|P|2.5
 * PID|1||PAT001||张三^^^||19800101|M
 * OBR|1||OBS001|ALARM|||20240115115500
 * OBX|1|NM|HeartRate^心率||95|bpm|60-100|N|||F|||20240115115500
 * OBX|2|NM|SpO2^血氧饱和度||88|%|90-100|L|||F|||20240115115500
 * OBX|3|NM|BloodPressure^血压||150/95|mmHg|90-140/60-90|N|||F|||20240115115500
 */
class HL7Parser extends ProtocolAdapter {
  constructor() {
    super();
    this.protocolName = 'HL7 v2.x';
  }

  /**
   * 检查消息是否匹配 HL7 v2.x 格式
   * @param {string} rawMessage - 原始消息
   * @returns {boolean}
   */
  matches(rawMessage) {
    if (!rawMessage || typeof rawMessage !== 'string') {
      return false;
    }
    return rawMessage.trim().startsWith('MSH|');
  }

  /**
   * 获取协议名称
   * @returns {string}
   */
  getProtocolName() {
    return this.protocolName;
  }

  /**
   * 解析 HL7 v2.x 报警消息
   * @param {string} rawMessage - HL7 原始消息
   * @returns {object} 标准化报警对象
   */
  parseAlarm(rawMessage) {
    if (!this.matches(rawMessage)) {
      throw new Error('消息格式不匹配 HL7 v2.x');
    }

    const segments = rawMessage.trim().split(/\r?\n/);
    const alarm = {
      id: this._generateAlarmId(),
      timestamp: new Date().toISOString(),
      protocol: this.protocolName,
      raw: rawMessage,
      bedId: null,
      alarmType: null,
      alarmLevel: null,
      duration: null,
      vitals: {}
    };

    for (const segment of segments) {
      const fields = segment.split('|');
      const segmentType = fields[0];

      switch (segmentType) {
        case 'MSH':
          this._parseMSH(fields, alarm);
          break;
        case 'PID':
          this._parsePID(fields, alarm);
          break;
        case 'OBR':
          this._parseOBR(fields, alarm);
          break;
        case 'OBX':
          this._parseOBX(fields, alarm);
          break;
      }
    }

    // 根据报警级别判定优先级评分基础值
    alarm.alarmLevelScore = this._levelToScore(alarm.alarmLevel);

    return alarm;
  }

  /**
   * 解析 MSH 段（消息头）
   */
  _parseMSH(fields, alarm) {
    // MSH|0^1^2|3^4|5|6|7||8|9|10|11|P|12
    if (fields.length > 9) {
      alarm.messageType = fields[9]; // e.g., ORU^R01
    }
  }

  /**
   * 解析 PID 段（患者信息）
   */
  _parsePID(fields, alarm) {
    // PID|0|1|2|3|4|5|6|7|8|9...
    // 床位号通常在 PID-3 或通过其他方式关联
    if (fields.length > 3) {
      alarm.patientId = fields[3];
    }
    // PID-5 包含患者姓名
    if (fields.length > 5) {
      alarm.patientName = fields[5].split('^')[0];
    }
  }

  /**
   * 解析 OBR 段（观察请求）
   */
  _parseOBR(fields, alarm) {
    // OBR|0|1|2|3|4||5|6...
    // OBR-3 为检查/报警标识
    if (fields.length > 3) {
      alarm.orderId = fields[3];
    }
    // OBR-7 为观察时间（可能用作报警发生时间）
    if (fields.length > 7 && fields[7]) {
      alarm.alarmStartTime = this._parseHL7DateTime(fields[7]);
    }
  }

  /**
   * 解析 OBX 段（观察结果）
   * 包含生命体征和报警信息
   */
  _parseOBX(fields, alarm) {
    // OBX|0|1|2|3|4|5|6|7|8|9|10|11|12...
    // OBX-2: 值类型 (NM=数值, ST=字符串, etc.)
    // OBX-3: 观察标识符 (代码^名称)
    // OBX-5: 观察值
    // OBX-6: 单位
    // OBX-7: 参考范围
    // OBX-8: 异常标志 (H=高, L=低, N=正常, etc.)

    if (fields.length < 5) return;

    const valueType = fields[2];
    const observationId = fields[3]; // e.g., HeartRate^心率
    const observationValue = fields[5];
    const unit = fields[6] || '';
    const referenceRange = fields[7] || '';
    const abnormalFlag = fields[8] || 'N';

    const [code, name] = observationId.split('^');

    const vital = {
      code: code,
      name: name || code,
      value: observationValue,
      unit: unit,
      referenceRange: referenceRange,
      abnormalFlag: abnormalFlag
    };

    // 床位号可以从 OBX 段中提取（如果包含在观察标识中）
    if (code.toLowerCase().includes('bed') && !alarm.bedId) {
      alarm.bedId = observationValue;
    }

    // 根据代码类型设置报警类型和级别
    this._processVitalObservation(code, observationValue, abnormalFlag, alarm);

    // 存储生命体征
    alarm.vitals[code] = vital;
  }

  /**
   * 根据生命体征代码处理报警类型和级别
   */
  _processVitalObservation(code, value, abnormalFlag, alarm) {
    const codeLower = code.toLowerCase();

    // 心率相关
    if (codeLower.includes('heartrate') || codeLower.includes('hr')) {
      alarm.alarmType = alarm.alarmType || '心律不齐';
      const numValue = parseFloat(value);
      if (!isNaN(numValue)) {
        alarm.vitals.heartRate = numValue;
        // 根据异常标志设置级别
        if (abnormalFlag === 'H' || abnormalFlag === 'L') {
          alarm.alarmLevel = this._determineLevel('心率', numValue, abnormalFlag);
        }
      }
    }

    // 血氧饱和度
    if (codeLower.includes('spo2') || codeLower.includes(' pulsox')) {
      alarm.alarmType = alarm.alarmType || '血氧低';
      const numValue = parseFloat(value);
      if (!isNaN(numValue)) {
        alarm.vitals.spo2 = numValue;
        if (abnormalFlag === 'L') {
          alarm.alarmLevel = numValue < 90 ? '高' : (numValue < 94 ? '中' : '低');
        }
      }
    }

    // 血压
    if (codeLower.includes('bloodpressure') || codeLower.includes('bp')) {
      alarm.alarmType = alarm.alarmType || '血压异常';
      alarm.vitals.bloodPressure = value; // e.g., "150/95"
      if (abnormalFlag === 'H' || abnormalFlag === 'L') {
        alarm.alarmLevel = '高';
      }
    }

    // 呼吸率
    if (codeLower.includes('respiration') || codeLower.includes('rr')) {
      alarm.alarmType = alarm.alarmType || '呼吸异常';
      const numValue = parseFloat(value);
      if (!isNaN(numValue)) {
        alarm.vitals.respirationRate = numValue;
      }
    }

    // 体温
    if (codeLower.includes('temperature') || codeLower.includes('temp')) {
      alarm.alarmType = alarm.alarmType || '体温异常';
      const numValue = parseFloat(value);
      if (!isNaN(numValue)) {
        alarm.vitals.temperature = numValue;
      }
    }

    // 如果没有设置报警级别，根据异常标志设置
    if (!alarm.alarmLevel) {
      if (abnormalFlag === 'H') alarm.alarmLevel = '高';
      else if (abnormalFlag === 'L') alarm.alarmLevel = abnormalFlag === 'L' && codeLower.includes('spo2') ? '高' : '中';
      else alarm.alarmLevel = '低';
    }

    // 设置默认床位号
    if (!alarm.bedId) {
      alarm.bedId = 'UNKNOWN';
    }
  }

  /**
   * 根据心率值和异常标志判定级别
   */
  _determineLevel(type, value, abnormalFlag) {
    if (type === '心率') {
      if (value > 150 || value < 40) return '高';
      if (value > 120 || value < 50) return '中';
      return '低';
    }
    return abnormalFlag === 'H' ? '高' : (abnormalFlag === 'L' ? '中' : '低');
  }

  /**
   * 将 HL7 日期时间格式转换为 ISO 格式
   * HL7 格式: YYYYMMDDHHmmss
   */
  _parseHL7DateTime(hl7DateTime) {
    if (!hl7DateTime || hl7DateTime.length < 14) {
      return new Date().toISOString();
    }
    const year = hl7DateTime.substring(0, 4);
    const month = hl7DateTime.substring(4, 6);
    const day = hl7DateTime.substring(6, 8);
    const hour = hl7DateTime.substring(8, 10);
    const minute = hl7DateTime.substring(10, 12);
    const second = hl7DateTime.substring(12, 14);
    return `${year}-${month}-${day}T${hour}:${minute}:${second}`;
  }

  /**
   * 生成唯一报警 ID
   */
  _generateAlarmId() {
    return `HL7_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
  }

  /**
   * 将报警级别映射为分数
   */
  _levelToScore(level) {
    switch (level) {
      case '高': return 1.0;
      case '中': return 0.6;
      case '低': return 0.3;
      default: return 0.5;
    }
  }
}

module.exports = HL7Parser;