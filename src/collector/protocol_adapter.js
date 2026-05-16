/**
 * 协议适配基类
 * 所有协议解析器需继承此类并实现抽象方法
 */
class ProtocolAdapter {
  /**
   * 解析报警消息
   * @param {string} rawMessage - 原始协议消息
   * @returns {object} 标准化报警对象
   */
  parseAlarm(rawMessage) {
    throw new Error('parseAlarm() must be implemented by subclass');
  }

  /**
   * 获取协议名称
   * @returns {string} 协议名称
   */
  getProtocolName() {
    throw new Error('getProtocolName() must be implemented by subclass');
  }

  /**
   * 验证消息格式是否匹配本协议
   * @param {string} rawMessage - 原始消息
   * @returns {boolean} 是否匹配
   */
  matches(rawMessage) {
    throw new Error('matches() must be implemented by subclass');
  }
}

module.exports = ProtocolAdapter;