const ProtocolAdapter = require('./protocol_adapter');

/**
 * IEEE 11073 协议解析器
 * 支持解析 IEEE 11073 (x73) 医学设备通信标准格式的报警消息
 *
 * IEEE 11073 报警消息示例（简化 ASN.1 风格表示）：
 * [MDC|ID|type|spec|attr|val] 或更接近实际设备的 JSON 导出格式
 *
 * 实际设备通常输出 JSON 格式的 x73 数据：
 * {
 *   "dev_id": "ICU-MONITOR-01",
 *   "bed_id": "Bed-05",
 *   "alarm": {
 *     "type": "arrhythmia",
 *     "level": "high",
 *     "duration": 30,
 *     "vitals": {...}
 *   }
 * }
 */
class IEEE11073Parser extends ProtocolAdapter {
  constructor() {
    super();
    this.protocolName = 'IEEE 11073';
  }

  /**
   * 检查消息是否匹配 IEEE 11073 格式
   * @param {string} rawMessage - 原始消息
   * @returns {boolean}
   */
  matches(rawMessage) {
    if (!rawMessage || typeof rawMessage !== 'string') {
      return false;
    }
    // 检查是否包含 IEEE 11073 特征
    // 1. JSON 格式带 dev_id 或 bed_id
    // 2. 包含 MDC (Medical Device Communications) 前缀
    // 3. 包含 x73 或 11073 标识
    const trimmed = rawMessage.trim();
    if (trimmed.startsWith('{') || trimmed.startsWith('[')) {
      try {
        const obj = JSON.parse(trimmed);
        // 检查是否为 IEEE 11073 格式的 JSON
        if (obj.dev_id || obj.bed_id || obj['x73'] || obj.MDC || obj.mdc) {
          return true;
        }
        // 检查嵌套结构
        if (obj.dev_id || obj.bed_id || obj.alarm || obj.vitals) {
          return true;
        }
      } catch {
        // 不是 JSON，尝试其他方式
      }
    }
    // 非 JSON 格式检测
    if (trimmed.includes('MDC|') || trimmed.includes('x73') || trimmed.includes('11073')) {
      return true;
    }
    return false;
  }

  /**
   * 获取协议名称
   * @returns {string}
   */
  getProtocolName() {
    return this.protocolName;
  }

  /**
   * 解析 IEEE 11073 报警消息
   * @param {string} rawMessage - 原始消息
   * @returns {object} 标准化报警对象
   */
  parseAlarm(rawMessage) {
    if (!this.matches(rawMessage)) {
      throw new Error('消息格式不匹配 IEEE 11073');
    }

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

    // 尝试 JSON 解析
    const trimmed = rawMessage.trim();
    if (trimmed.startsWith('{')) {
      try {
        const obj = JSON.parse(trimmed);
        this._parseJSONFormat(obj, alarm);
      } catch (e) {
        // JSON 解析失败，尝试其他格式
        this._parseTextFormat(trimmed, alarm);
      }
    } else {
      this._parseTextFormat(trimmed, alarm);
    }

    // 设置默认值
    if (!alarm.bedId) alarm.bedId = 'UNKNOWN';
    if (!alarm.alarmType) alarm.alarmType = '设备报警';
    if (!alarm.alarmLevel) alarm.alarmLevel = '中';

    // 根据报警级别判定优先级评分基础值
    alarm.alarmLevelScore = this._levelToScore(alarm.alarmLevel);

    return alarm;
  }

  /**
   * 解析 JSON 格式的 IEEE 11073 消息
   */
  _parseJSONFormat(obj, alarm) {
    // 提取设备 ID
    alarm.devId = obj.dev_id || obj.devId || obj.device_id || null;
    alarm.bedId = obj.bed_id || obj.bedId || obj.bed || null;

    // 提取报警信息
    if (obj.alarm) {
      const alarmData = obj.alarm;
      alarm.alarmType = this._normalizeAlarmType(alarmData.type || alarmData.alarm);
      alarm.alarmLevel = this._normalizeLevel(alarmData.level || alarmData.severity);
      alarm.duration = parseInt(alarmData.duration || alarmData.dur || 0, 10);
    } else if (obj.alert) {
      // 某些设备使用 alert 而非 alarm
      const alertData = obj.alert;
      alarm.alarmType = this._normalizeAlarmType(alertData.type);
      alarm.alarmLevel = this._normalizeLevel(alertData.level || alertData.severity);
      alarm.duration = parseInt(alertData.duration || 0, 10);
    }

    // 提取生命体征
    if (obj.vitals) {
      alarm.vitals = this._parseVitals(obj.vitals);
    } else if (obj.vital_signs) {
      alarm.vitals = this._parseVitals(obj.vital_signs);
    } else {
      // 直接在顶层
      alarm.vitals = this._parseVitals(obj);
    }
  }

  /**
   * 解析生命体征
   */
  _parseVitals(vitalsObj) {
    const vitals = {};

    // 心率 (Heart Rate)
    if (vitalsObj.heart_rate !== undefined || vitalsObj.heartRate !== undefined) {
      vitals.heartRate = parseFloat(vitalsObj.heart_rate || vitalsObj.heartRate);
    }

    // 血氧 (SpO2)
    if (vitalsObj.spo2 !== undefined || vitalsObj.SpO2 !== undefined) {
      vitals.spo2 = parseFloat(vitalsObj.spo2 || vitalsObj.SpO2);
    }

    // 血压 (Blood Pressure)
    if (vitalsObj.blood_pressure !== undefined || vitalsObj.bloodPressure !== undefined) {
      vitals.bloodPressure = vitalsObj.blood_pressure || vitalsObj.bloodPressure;
    } else if (vitalsObj.systolic !== undefined && vitalsObj.diastolic !== undefined) {
      vitals.bloodPressure = `${vitalsObj.systolic}/${vitalsObj.diastolic}`;
    }

    // 呼吸率 (Respiration Rate)
    if (vitalsObj.respiration_rate !== undefined || vitalsObj.respRate !== undefined) {
      vitals.respirationRate = parseFloat(vitalsObj.respiration_rate || vitalsObj.respRate);
    }

    // 体温 (Temperature)
    if (vitalsObj.temperature !== undefined || vitalsObj.temp !== undefined) {
      vitals.temperature = parseFloat(vitalsObj.temperature || vitalsObj.temp);
    }

    return vitals;
  }

  /**
   * 解析文本格式的 IEEE 11073 消息
   * 格式如: MDC|DEV_ID|xxx|BED_ID|xxx|ALARM|type|xxx|LEVEL|xxx|DUR|xxx
   */
  _parseTextFormat(text, alarm) {
    const parts = text.split('|');

    for (let i = 0; i < parts.length; i++) {
      const key = parts[i].toUpperCase();
      const value = parts[i + 1];

      switch (key) {
        case 'DEV_ID':
        case 'DEVICE_ID':
          alarm.devId = value;
          break;
        case 'BED_ID':
        case 'BEDID':
          alarm.bedId = value;
          break;
        case 'ALARM':
        case 'TYPE':
          alarm.alarmType = this._normalizeAlarmType(value);
          break;
        case 'LEVEL':
        case 'SEVERITY':
          alarm.alarmLevel = this._normalizeLevel(value);
          break;
        case 'DUR':
        case 'DURATION':
          alarm.duration = parseInt(value, 10);
          break;
      }
    }
  }

  /**
   * 标准化报警类型
   */
  _normalizeAlarmType(type) {
    if (!type) return '设备报警';

    const typeLower = String(type).toLowerCase();

    if (typeLower.includes('arrhythm') || typeLower.includes('心律')) {
      return '心律不齐';
    }
    if (typeLower.includes('spo2') || typeLower.includes('血氧') || typeLower.includes('pulse')) {
      return '血氧低';
    }
    if (typeLower.includes('bp') || typeLower.includes('blood') || typeLower.includes('血压')) {
      return '血压异常';
    }
    if (typeLower.includes('resp') || typeLower.includes('呼吸')) {
      return '呼吸异常';
    }
    if (typeLower.includes('temp') || typeLower.includes('体温')) {
      return '体温异常';
    }
    if (typeLower.includes('hr') || typeLower.includes('heart') || typeLower.includes('心率')) {
      return '心率异常';
    }

    return type;
  }

  /**
   * 标准化报警级别
   */
  _normalizeLevel(level) {
    if (!level) return '中';

    const levelStr = String(level).toLowerCase();

    if (levelStr === 'high' || levelStr === 'h' || levelStr === '高' || levelStr === 'critical') {
      return '高';
    }
    if (levelStr === 'medium' || levelStr === 'm' || levelStr === '中' || levelStr === 'warning') {
      return '中';
    }
    if (levelStr === 'low' || levelStr === 'l' || levelStr === '低' || levelStr === 'info') {
      return '低';
    }

    return '中';
  }

  /**
   * 生成唯一报警 ID
   */
  _generateAlarmId() {
    return `x73_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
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

module.exports = IEEE11073Parser;