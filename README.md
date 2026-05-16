# ICU Alarm Priority Filter（ICU 报警优先级过滤工具）

## 项目简介

ICU 报警优先级过滤工具旨在帮助 ICU 护士在海量监护仪报警中快速识别高危报警，减少漏报风险，提高响应效率。

## 核心模块

1. **数据采集模块（collector）**：从模拟/真实监护仪采集报警数据，支持 WebSocket 接收；含协议适配层（HL7/IEEE 11073）
2. **报警规则引擎（engine）**：多参数加权优先级算法（级别×0.4 + 持续时长×0.3 + 生命体征偏离度×0.3）；支持规则热更新
3. **优先级路由与去重模块（router）**：同类报警合并（同一患者5分钟内同类型报警合并）、过滤低危报警、TOP3 排序
4. **Web 大屏展示模块（web）**：WebSocket 实时推送、TOP3 列表渲染、移动端告警卡片

## 目标岗位

- **ICU 护士**：24小时值班，需快速识别高危报警
- **护士长**：每日查房，查看报警统计
- **值班医师**：随时接收高危报警通知

## 技术栈

- **后端**：Node.js（实时数据流处理、WebSocket）+ Python（报警规则引擎）
- **前端**：轻量级 Web 页面
- **实时队列**：内存模拟（可选 Redis）

## 安装

```bash
# 安装 Node.js 依赖
npm install

# 安装 Python 依赖
pip install -r requirements.txt
```

## 使用

### CLI 模式

```bash
# 导入报警数据
node src/cli/alarm_cli.js load-file data/mock_alarms.json

# 处理报警并输出 TOP3
node src/cli/alarm_cli.js process

# 启动 WebSocket 服务
node src/cli/alarm_cli.js serve

# 查看统计信息
node src/cli/alarm-cli.js stats
```

### Web 大屏

启动服务后访问 `src/web/index.html` 即可查看实时 TOP3 报警列表。

## 数据格式

报警数据采用 JSON 格式，字段说明：

| 字段 | 类型 | 说明 |
|------|------|------|
| id | string | 报警唯一标识 |
| bedId | string | 床位号 |
| alarmType | string | 报警类型 |
| alarmLevel | string | 报警级别（高/中/低） |
| duration | number | 持续时长（分钟） |
| vitals | object | 生命体征参数 |
| timestamp | string | 时间戳（ISO 8601） |

## 优先级计算公式

```
优先级评分 = 级别权重×0.4 + 持续时长权重×0.3 + 生命体征偏离度×0.3
```

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
