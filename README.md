# ShadowWins

Shadowverse（影之诗）相关工具集合，包含两个子项目。

## 目录结构

| 目录 | 语言 | 说明 |
| --- | --- | --- |
| [shadowverse](./shadowverse) | Java / Maven | 从 [shadowverse-wins](https://shadowverse-wins.com/) 抓取各职业连胜卡组数量，统计总数与各职业数量。 |
| [SVCardRecog](./SVCardRecog) | Python | 基于 OpenCV 模板匹配的卡组截图卡牌识别工具。 |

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

- 仓库不包含任何运行期抓取数据、玩家信息、IDE 配置或虚拟环境。
- `shadowverse` 采用 AGPL-3.0 许可，详见 [LICENSE](./shadowverse/LICENSE)。
