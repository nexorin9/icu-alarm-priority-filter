/**
 * 报警数据采集服务测试
 */
const AlarmCollector = require('../src/collector/alarm_collector');

describe('AlarmCollector', () => {
  let collector;
  const TEST_PORT = 19999;

  beforeEach(() => {
    collector = new AlarmCollector();
  });

  afterEach(async () => {
    if (collector.isRunning()) {
      await collector.stopServer();
    }
  });

  describe('startServer / stopServer', () => {
    test('启动服务器后 isRunning 返回 true', async () => {
      await collector.startServer(TEST_PORT);
      expect(collector.isRunning()).toBe(true);
    });

    test('重复启动抛出错误', async () => {
      await collector.startServer(TEST_PORT);
      await expect(collector.startServer(TEST_PORT + 1)).rejects.toThrow('Server already running');
    });

    test('停止服务器后 isRunning 返回 false', async () => {
      await collector.startServer(TEST_PORT);
      await collector.stopServer();
      expect(collector.isRunning()).toBe(false);
    });

    test('未启动时停止不抛错', async () => {
      await expect(collector.stopServer()).resolves.toBeUndefined();
    });
  });

  describe('onAlarmReceived', () => {
    test('收到 JSON 报警后触发回调', async () => {
      const receivedAlarms = [];
      collector.onAlarmReceived(alarm => receivedAlarms.push(alarm));

      await collector.startServer(TEST_PORT);

      const ws = new (require('ws'))(`ws://localhost:${TEST_PORT}`);
      await new Promise(resolve => ws.on('open', resolve));

      const testAlarm = {
        id: 'test_001',
        bed_id: 'B201',
        alarm_type: '心律不齐',
        alarm_level: 3,
        duration_minutes: 10,
        vitals: { heart_rate: 120, blood_pressure_systolic: 150, blood_pressure_diastolic: 95, oxygen_saturation: 88 }
      };

      ws.send(JSON.stringify(testAlarm));
      await new Promise(resolve => setTimeout(resolve, 200));

      expect(receivedAlarms.length).toBe(1);
      expect(receivedAlarms[0].id).toBe('test_001');
      expect(receivedAlarms[0].bed_id).toBe('B201');
      expect(receivedAlarms[0]._receivedAt).toBeDefined();

      ws.close();
    });

    test('多个回调都会被触发', async () => {
      const cb1 = jest.fn();
      const cb2 = jest.fn();
      collector.onAlarmReceived(cb1);
      collector.onAlarmReceived(cb2);

      await collector.startServer(TEST_PORT);

      const ws = new (require('ws'))(`ws://localhost:${TEST_PORT}`);
      await new Promise(resolve => ws.on('open', resolve));

      ws.send(JSON.stringify({ id: 'test_002', bed_id: 'B202', alarm_type: '血氧低', alarm_level: 2, duration_minutes: 5, vitals: {} }));
      await new Promise(resolve => setTimeout(resolve, 100));

      expect(cb1).toHaveBeenCalledTimes(1);
      expect(cb2).toHaveBeenCalledTimes(1);

      ws.close();
    });
  });

  describe('onClientConnected / onClientDisconnected', () => {
    test('客户端连接时触发回调', async () => {
      const connectedAddrs = [];
      collector.onClientConnected(addr => connectedAddrs.push(addr));

      await collector.startServer(TEST_PORT);

      const ws = new (require('ws'))(`ws://localhost:${TEST_PORT}`);
      await new Promise(resolve => ws.on('open', resolve));

      // 等待服务器处理连接
      await new Promise(resolve => setTimeout(resolve, 200));
      expect(connectedAddrs.length).toBeGreaterThanOrEqual(1);

      ws.close();
    });

    test('客户端断开时触发回调', async () => {
      const disconnectedAddrs = [];
      collector.onClientDisconnected(addr => disconnectedAddrs.push(addr));

      await collector.startServer(TEST_PORT);

      const ws = new (require('ws'))(`ws://localhost:${TEST_PORT}`);
      await new Promise(resolve => ws.on('open', resolve));
      ws.close();

      await new Promise(resolve => setTimeout(resolve, 200));
      expect(disconnectedAddrs.length).toBeGreaterThanOrEqual(1);
    });
  });

  describe('getClientCount', () => {
    test('返回当前连接的客户端数量', async () => {
      await collector.startServer(TEST_PORT);

      expect(collector.getClientCount()).toBe(0);

      const ws1 = new (require('ws'))(`ws://localhost:${TEST_PORT}`);
      await new Promise(resolve => ws1.on('open', resolve));
      expect(collector.getClientCount()).toBe(1);

      const ws2 = new (require('ws'))(`ws://localhost:${TEST_PORT}`);
      await new Promise(resolve => ws2.on('open', resolve));
      expect(collector.getClientCount()).toBe(2);

      ws1.close();
      ws2.close();
    });
  });

  describe('broadcast', () => {
    test('向所有客户端广播消息', async () => {
      await collector.startServer(TEST_PORT);

      const ws1 = new (require('ws'))(`ws://localhost:${TEST_PORT}`);
      const ws2 = new (require('ws'))(`ws://localhost:${TEST_PORT}`);
      await Promise.all([
        new Promise(resolve => ws1.on('open', resolve)),
        new Promise(resolve => ws2.on('open', resolve))
      ]);

      const received1 = [];
      const received2 = [];
      ws1.on('message', data => received1.push(JSON.parse(data.toString())));
      ws2.on('message', data => received2.push(JSON.parse(data.toString())));

      const broadcastAlarm = { id: 'broadcast_001', bed_id: 'B301', alarm_type: '血压高', alarm_level: 1, duration_minutes: 3, vitals: {} };
      collector.broadcast(broadcastAlarm);

      await new Promise(resolve => setTimeout(resolve, 100));

      expect(received1.length).toBe(1);
      expect(received1[0].id).toBe('broadcast_001');
      expect(received2.length).toBe(1);
      expect(received2[0].id).toBe('broadcast_001');

      ws1.close();
      ws2.close();
    });
  });
});
