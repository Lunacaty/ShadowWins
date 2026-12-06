# ShadowWins

Shadowverse（影之诗）相关工具集合，包含两个传统子项目与一个一体化桌面应用。

## 目录结构

| 目录 | 技术栈 | 说明 |
| --- | --- | --- |
| [ShadowWinsStudio](./ShadowWinsStudio) | Python / FastAPI + React / Vite + Electron | **一体化桌面应用**：把下面两个传统项目重写融合，含连胜采集、卡牌图鉴、可视化分类规则、OpenCV 识别、留存分析与 20 套主题。 |
| [shadowverse](./shadowverse) | Java / Maven | 从 [shadowverse-wins](https://shadowverse-wins.com/) 抓取各职业连胜卡组数量，统计总数与各职业数量。 |
| [SVCardRecog](./SVCardRecog) | Python | 基于 OpenCV 模板匹配的卡组截图卡牌识别工具。 |

## ShadowWinsStudio（推荐）

一体化桌面应用，Python 后端（FastAPI + SQLite + OpenCV）+ React 前端 + Electron 壳。

```bash
# 后端
cd ShadowWinsStudio/backend && pip install -r requirements.txt && python run.py
# 前端
cd ShadowWinsStudio/frontend && npm install && npm run build
# 桌面端
cd ShadowWinsStudio/desktop && npm install && npm run dev
```

详见 [ShadowWinsStudio/README.md](./ShadowWinsStudio/README.md)。

## shadowverse

爬虫与统计程序。

```bash
cd shadowverse
mvn clean package
java -jar target/shadowverse.jar
```

## SVCardRecog

卡牌识别程序，依赖 `requirements` 中的库（opencv-python、imagehash、Pillow、numpy）。
运行时需要把卡牌模板图片放到 `data/card/` 下（本仓库不含抓取数据）。

```bash
cd SVCardRecog
python main.py
```

## 说明

- 仓库不包含任何运行期抓取数据、玩家信息、IDE 配置、虚拟环境、依赖目录或打包产物。
- 各子项目采用 AGPL-3.0 许可，详见对应目录下的 `LICENSE`。
