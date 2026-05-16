/**
 * 协议适配层测试
 * 测试 HL7 v2.x 和 IEEE 11073 协议解析器
 */

const HL7Parser = require('../src/collector/hl7_parser');
const IEEE11073Parser = require('../src/collector/ieee11073_parser');

// HL7 测试消息
const HL7_ALARM_MESSAGE = `MSH|^~\\&|METALINK|ICU01|||20240115120000||ORU^R01|MSG001|P|2.5
PID|1||PAT001||张三^^^||19800101|M
OBR|1||OBS001|ALARM|||20240115115500
OBX|1|NM|HeartRate^心率||95|bpm|60-100|H|||F|||20240115115500
OBX|2|NM|SpO2^血氧饱和度||88|%|90-100|L|||F|||20240115115500
OBX|3|NM|BloodPressure^血压||150/95|mmHg|90-140/60-90|N|||F|||20240115115500`;

const HL7_SIMPLE_MESSAGE = `MSH|^~\\&|MONITOR|ICU02|||20240115130000||ORU^R01|MSG002|P|2.5
PID|1||PAT002||李四^^^||19750520|M
OBX|1|NM|SpO2^血氧||87|%|90-100|L|||F|||20240115125500`;

const HL7_INVALID_MESSAGE = `EVN|A08|20240115120000
PID|1||PAT003||王五^^^||19901010|F`;

// IEEE 11073 测试消息 (JSON 格式)
const IEEE11073_JSON_MESSAGE = JSON.stringify({
  dev_id: 'ICU-MONITOR-05',
  bed_id: 'Bed-12',
  alarm: {
    type: 'arrhythmia',
    level: 'high',
    duration: 45
  },
  vitals: {
    heart_rate: 125,
    spo2: 92,
    blood_pressure: '145/88',
    respiration_rate: 22,
    temperature: 37.2
  }
});

const IEEE11073_ALERT_MESSAGE = JSON.stringify({
  dev_id: 'ICU-MONITOR-03',
  bed_id: 'Bed-07',
  alert: {
    type: 'low_spo2',
    level: 'high',
    duration: 30
  },
  vitals: {
    heart_rate: 78,
    spo2: 85,
    blood_pressure: '120/80'
  }
});

const IEEE11073_SIMPLE_MESSAGE = JSON.stringify({
  bed_id: 'Bed-03',
  alarm: {
    type: 'bp_high',
    level: 'medium'
  },
  vitals: {
    spo2: 96,
    heartRate: 72
  }
});

// IEEE 11073 文本格式
const IEEE11073_TEXT_MESSAGE = 'MDC|DEV_ID|ICU-MON-01|BED_ID|Bed-15|ALARM|arrhythmia|LEVEL|high|DUR|60';

// ============ HL7 Parser Tests ============

describe('HL7Parser', () => {
  let hl7Parser;

  beforeEach(() => {
    hl7Parser = new HL7Parser();
  });

  describe('matches()', () => {
    test('检测有效的 HL7 消息', () => {
      expect(hl7Parser.matches(HL7_ALARM_MESSAGE)).toBe(true);
    });

    test('检测无效消息', () => {
      expect(hl7Parser.matches(HL7_INVALID_MESSAGE)).toBe(false);
    });

    test('检测空消息', () => {
      expect(hl7Parser.matches('')).toBe(false);
    });
  });

  describe('getProtocolName()', () => {
    test('返回正确的协议名称', () => {
      expect(hl7Parser.getProtocolName()).toBe('HL7 v2.x');
    });
  });

  describe('parseAlarm()', () => {
    test('解析完整 HL7 消息', () => {
      const alarm = hl7Parser.parseAlarm(HL7_ALARM_MESSAGE);
      expect(alarm.id).toMatch(/^HL7_/);
      expect(alarm.protocol).toBe('HL7 v2.x');
      expect(alarm.patientName).toBe('张三');
      expect(alarm.alarmType).toBe('心律不齐');
      expect(alarm.alarmLevel).toBe('高');
      expect(Object.keys(alarm.vitals).length).toBeGreaterThan(0);
      expect(alarm.vitals.heartRate).toBe(95);
      expect(alarm.vitals.spo2).toBe(88);
      expect(alarm.vitals.bloodPressure).toBe('150/95');
    });

    test('解析简单 HL7 消息', () => {
      const alarm = hl7Parser.parseAlarm(HL7_SIMPLE_MESSAGE);
      expect(alarm.patientName).toBe('李四');
      expect(alarm.alarmType).toBe('血氧低');
      expect(alarm.alarmLevel).toBe('高');
    });

    test('解析无效消息时抛出错误', () => {
      expect(() => hl7Parser.parseAlarm(HL7_INVALID_MESSAGE)).toThrow('消息格式不匹配 HL7 v2.x');
    });

    test('解析 null 时抛出错误', () => {
      expect(() => hl7Parser.parseAlarm(null)).toThrow();
    });
  });
});

// ============ IEEE 11073 Parser Tests ============

describe('IEEE11073Parser', () => {
  let ieeeParser;

  beforeEach(() => {
    ieeeParser = new IEEE11073Parser();
  });

  describe('matches()', () => {
    test('检测 JSON 格式消息', () => {
      expect(ieeeParser.matches(IEEE11073_JSON_MESSAGE)).toBe(true);
    });

    test('检测 alert 格式消息', () => {
      expect(ieeeParser.matches(IEEE11073_ALERT_MESSAGE)).toBe(true);
    });

    test('检测文本格式消息', () => {
      expect(ieeeParser.matches(IEEE11073_TEXT_MESSAGE)).toBe(true);
    });

    test('检测无关文本', () => {
      expect(ieeeParser.matches('this is completely unrelated text')).toBe(false);
    });
  });

  describe('getProtocolName()', () => {
    test('返回正确的协议名称', () => {
      expect(ieeeParser.getProtocolName()).toBe('IEEE 11073');
    });
  });

  describe('parseAlarm()', () => {
    test('解析 JSON 完整消息', () => {
      const alarm = ieeeParser.parseAlarm(IEEE11073_JSON_MESSAGE);
      expect(alarm.id).toMatch(/^x73_/);
      expect(alarm.protocol).toBe('IEEE 11073');
      expect(alarm.devId).toBe('ICU-MONITOR-05');
      expect(alarm.bedId).toBe('Bed-12');
      expect(alarm.alarmType).toBe('心律不齐');
      expect(alarm.alarmLevel).toBe('高');
      expect(alarm.duration).toBe(45);
      expect(Object.keys(alarm.vitals).length).toBeGreaterThanOrEqual(4);
      expect(alarm.vitals.heartRate).toBe(125);
      expect(alarm.vitals.spo2).toBe(92);
      expect(alarm.vitals.bloodPressure).toBe('145/88');
    });

    test('解析 alert 格式消息', () => {
      const alarm = ieeeParser.parseAlarm(IEEE11073_ALERT_MESSAGE);
      expect(alarm.alarmType).toBe('血氧低');
      expect(alarm.alarmLevel).toBe('高');
    });

    test('解析简单消息', () => {
      const alarm = ieeeParser.parseAlarm(IEEE11073_SIMPLE_MESSAGE);
      expect(alarm.bedId).toBe('Bed-03');
      expect(alarm.alarmType).toBe('血压异常');
      expect(alarm.alarmLevel).toBe('中');
    });

    test('解析文本格式消息', () => {
      const alarm = ieeeParser.parseAlarm(IEEE11073_TEXT_MESSAGE);
      expect(alarm.bedId).toBe('Bed-15');
      expect(alarm.alarmType).toBe('心律不齐');
      expect(alarm.alarmLevel).toBe('高');
      expect(alarm.duration).toBe(60);
    });
  });
});