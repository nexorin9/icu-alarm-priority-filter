/**
 * 报警数据采集服务
 * 通过 WebSocket 接收监护仪报警数据
 */
const { WebSocketServer, WebSocket } = require('ws');
const HL7Parser = require('./hl7_parser');
const IEEE11073Parser = require('./ieee11073_parser');

class AlarmCollector {
  constructor() {
    this.wss = null;
    this.port = null;
    this.alarmCallbacks = [];
    this.clientCallbacks = { connected: [], disconnected: [] };
    this.clients = new Set();
    this.parsers = [new HL7Parser(), new IEEE11073Parser()];
  }

  /**
   * 启动 WebSocket 服务器
   * @param {number} port - 监听端口
   * @returns {Promise<void>}
   */
  startServer(port) {
    return new Promise((resolve, reject) => {
      if (this.wss) {
        reject(new Error('Server already running'));
        return;
      }

      this.port = port;
      this.wss = new WebSocketServer({ port });

      this.wss.on('listening', () => {
        resolve();
      });

      this.wss.on('connection', (ws, req) => {
        const clientAddr = req.socket.remoteAddress;
        this.clients.add(ws);

        this.clientCallbacks.connected.forEach(cb => cb(clientAddr));

        ws.on('message', (data) => {
          this._handleMessage(data, ws);
        });

        ws.on('close', () => {
          this.clients.delete(ws);
          this.clientCallbacks.disconnected.forEach(cb => cb(clientAddr));
        });

        ws.on('error', (err) => {
          console.error('Client socket error:', err.message);
          this.clients.delete(ws);
        });
      });

      this.wss.on('error', (err) => {
        reject(err);
      });
    });
  }

  /**
   * 处理接收到的消息
   * @param {Buffer|string} data - 原始消息数据
   * @param {WebSocket} client - 客户端连接
   */
  _handleMessage(data, client) {
    let rawMessage = data.toString();
    let alarm = null;

    // 优先尝试直接 JSON 解析（原生报警格式）
    const trimmed = rawMessage.trim();
    if (trimmed.startsWith('{') || trimmed.startsWith('[')) {
      try {
        const parsed = JSON.parse(trimmed);
        // 检查是否为原生报警 JSON（包含 alarm_level 等关键字段）
        if (parsed.alarm_level !== undefined || parsed.alarm_type !== undefined || parsed.bed_id !== undefined) {
          alarm = parsed;
        }
      } catch (e) {
        // JSON 解析失败，继续尝试协议解析
      }
    }

    // 如果不是原生 JSON 格式，尝试用各协议解析器解析
    if (!alarm) {
      for (const parser of this.parsers) {
        if (parser.matches(rawMessage)) {
          try {
            alarm = parser.parseAlarm(rawMessage);
            break;
          } catch (e) {
            // 继续尝试其他解析器
          }
        }
      }
    }

    // 无法解析
    if (!alarm) {
      console.warn('Failed to parse alarm message:', rawMessage.substring(0, 100));
      return;
    }

    // 添加来源信息
    alarm._source = client._remoteAddress || 'unknown';
    alarm._receivedAt = new Date().toISOString();

    // 触发回调
    this.alarmCallbacks.forEach(cb => {
      try {
        cb(alarm);
      } catch (e) {
        console.error('Alarm callback error:', e.message);
      }
    });
  }

  /**
   * 注册报警处理回调
   * @param {function} callback - 报警处理函数 (alarm) => void
   */
  onAlarmReceived(callback) {
    this.alarmCallbacks.push(callback);
  }

  /**
   * 注册客户端连接回调
   * @param {function} callback - 连接回调 (remoteAddress) => void
   */
  onClientConnected(callback) {
    this.clientCallbacks.connected.push(callback);
  }

  /**
   * 注册客户端断开回调
   * @param {function} callback - 断开回调 (remoteAddress) => void
   */
  onClientDisconnected(callback) {
    this.clientCallbacks.disconnected.push(callback);
  }

  /**
   * 发送报警到所有连接的客户端
   * @param {object} alarm - 报警对象
   */
  broadcast(alarm) {
    const message = JSON.stringify(alarm);
    this.clients.forEach(client => {
      if (client.readyState === WebSocket.OPEN) {
        client.send(message);
      }
    });
  }

  /**
   * 主动向模拟监护仪发送查询请求
   * @param {string} deviceId - 设备ID
   */
  queryDevice(deviceId) {
    const queryMsg = JSON.stringify({ type: 'query', deviceId, timestamp: new Date().toISOString() });
    this.clients.forEach(client => {
      if (client.readyState === WebSocket.OPEN) {
        client.send(queryMsg);
      }
    });
  }

  /**
   * 获取当前连接的客户端数量
   * @returns {number}
   */
  getClientCount() {
    return this.clients.size;
  }

  /**
   * 检查服务器是否运行中
   * @returns {boolean}
   */
  isRunning() {
    return this.wss !== null;
  }

  /**
   * 优雅关闭服务器
   * @returns {Promise<void>}
   */
  stopServer() {
    return new Promise((resolve) => {
      if (!this.wss) {
        resolve();
        return;
      }

      // 关闭所有客户端连接
      this.clients.forEach(client => {
        client.terminate();
      });
      this.clients.clear();

      // 关闭服务器
      this.wss.close(() => {
        this.wss = null;
        this.port = null;
        resolve();
      });
    });
  }
}

module.exports = AlarmCollector;