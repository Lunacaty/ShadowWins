# ShadowWins Studio

将原有 **Java 连胜采集程序 (`shadowverse`)** 与 **Python 卡牌识别分析程序 (`SVCardRecog`)** 彻底重写并融合为一体化的桌面应用：

- **Python 后端（FastAPI + SQLite + OpenCV + Matplotlib）**：统一承担 `shadowverse-wins.com` 高并发异步采集、`svwbmeta.com/cards` 卡牌与卡图同步代理、16 尺度模板自动裁切生成、OpenCV 卡组识别分类引擎、跨弹玩家留存分析及 300 DPI 高清饼图导出。
- **TypeScript + React + Vite 前端**：完整继承 [Lunacaty/TiebaAnalytics](https://github.com/Lunacaty/TiebaAnalytics) 的 **20 套艺术主题与动态 SVG 背景舞台**，并严格贯彻 **「凡有字的，皆须段级微渐变」** 视觉原则（附带 `npm run audit:gradient` 自动化审计脚本）。
- **Electron 桌面端**：一键托管 Python 后端生命周期，并内置 Chromium 同步桥（`desktop/src/svwbBridge.ts`），即使 `svwbmeta.com` 启用 Cloudflare 防护也能免手动抓取影之诗2全量卡牌与卡图 URL。

---

## 核心功能一览

1. **环境总览 & 一键导出卡组饼图**
   - 按卡包、职业、分组实时筛选连胜样本，展示 KPI、卡组形态/七大职业环形饼图、职业排行柱状图与每日趋势图。
   - 支持小占比自动合并，一键导出 **当前主题配色高清 PNG 饼图**、**矢量 SVG**、**后端 300 DPI 出版级 PNG** 以及 **CSV 明细表**。
2. **影之诗2 卡牌图鉴（连通 `https://svwbmeta.com/cards`）**
   - 支持直连同步 + Electron 内置浏览器穿透同步 + JSON 导入，前端通过本地缓存代理流畅显示卡图。
   - 直接在页面勾选多张卡牌组成某个卡组的关键卡集（AND / OR 逻辑），并一键按随从/法术/护符标准裁切生成 16 种 OpenCV 多尺度识别模板，彻底告别人工找卡与存图。
3. **可视化卡组分类规则工坊**
   - 取代原 `classifier61~67.py` 手写规则文件，支持可视化增删改查、优先级排序、AND/OR/排除卡逻辑，并已无损迁移原第 67 弹全部规则（同时修复了原代码中的两处布尔表达式笔误）。
4. **shadowverse-wins 连胜数据采集中心（原 Java 项目重写）**
   - 保留原自适应起始页估算、七职业并发抓取、钻石组对照与卡组截图保存，升级为异步协程引擎、实时进度条、可停止任务与 SQLite 持久化。
5. **OpenCV 卡牌识别与复核工作台（原 SVCardRecog 升级）**
   - 支持对已采集卡组批量识别、上传单张卡组截图即时测试并叠加可视化检测框、人工修正分类结果（替代 `check.py`）与一键重置回滚（替代 `return_deck.py`）。
6. **跨弹玩家活跃度与留存分析（原 `processResult.py` + `analysis.py` 升级）**
   - 对比任意两弹数据，自动统计连续活跃玩家占比、多次上传高活跃玩家、同卡组重复上榜专精玩家及高活跃玩家排行榜。
7. **20 套艺术主题与整段微渐变体系**
   - 完整内置：白绿茉莉、蓝白绣球、水墨国风、蓝黑雪夜、简笔画、红白拼贴、羊皮纸、日式浮世绘、群星太空、赛博朋克、蒸汽波、现代科技、冒险卡通、奇幻二次元、萌系Q版、像素艺术、埃及壁画、WinXP、1999、波普艺术。

---

## 快速启动

### 1. 启动 Python 后端
```bash
cd backend
pip install -r requirements.txt
python run.py
```
后端默认监听 `http://127.0.0.1:8765`，首次启动会自动初始化 SQLite 数据库与示例演示数据（可在「环境总览」中随时清空）。

### 2. 启动 TypeScript 前端（开发模式）
```bash
cd frontend
npm install
npm run audit:gradient   # 验证 20 套主题整段文字微渐变规范
npm run dev              # 访问 http://127.0.0.1:5173
```

### 3. 启动 Electron 桌面端
```bash
# 先构建前端
cd frontend && npm run build

# 启动桌面端（自动拉起 Python 后端并启用 svwbmeta 内置浏览器同步桥）
cd ../desktop
npm install
npm run dev
```

Windows 用户也可直接双击根目录的 `start-dev.bat`（macOS/Linux 运行 `./start-dev.sh`）一键拉起前后端。

## 许可证

沿用原项目 `AGPL-3.0` 许可证。
