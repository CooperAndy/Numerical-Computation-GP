# A 数据交付包 – 2026-11-14 更新

**负责人**: 代号 A  
**原始交付日期**: 2026-11-12  
**本次更新日期**: 2026-11-14  
**用途**: Numerical Computation Group Project – 周期三次样条汽车二维外轮廓重建

## 1. 来源与获取

- **数据集**: TU Darmstadt Database (PASCAL annotated version)
- **官方页面**: https://www.robots.ox.ac.uk/~vgg/projects/pascal/VOC/databases.html
- **下载地址**: https://thor.robots.ox.ac.uk/pascal/VOC/databases/tud.tar.gz
- **本次重新获取日期**: 2026-11-14
- **来源归档 SHA-256**: `5b9940b3e663643f2b2188120045d51396d976567d59529231167a9469294134`
- **内容说明**: 50 辆车侧视原图 + 镜像共约 100 张；本包仅保留非镜像原图
- **使用条件记录**: 原包将其记录为“研究用途”，PASCAL 页面提供公开下载、作者、机构与引用，但未在 TU Darmstadt 条目展示单独的明确许可证文本。使用与再分发前应按课程/研究要求确认适用条款，并正确引用 Leibe、Leonardis 与 Schiele。

## 2. 本包交付内容（满足 11/12 关卡最低要求并超额）

共 **20** 个去重、可配对、外轮廓完整的样本：保留原有 10 个名称与 ID，并从同一官方归档增加 10 个真实车辆组。

每个样本包含：
- `images/*.png`     原图
- `masks/*.png`      二值 mask（PNG 像素值 0/255；读取时按非零为前景）
- `overlays/*_overlay.png`  原图 + 半透明红填充 + 红色外轮廓
- `combos/*_combo.png`      三图并排预览（推荐直接打开检查）

另有：
- `manifest.csv`     固定样本清单（符合计划接口）
- `provenance.csv`   每个样本的归档成员路径与源文件 SHA-256
- `provenance_exclusions.csv` 镜像、多视图与不合格候选的排除记录
- `reference_v2/`    唯一保留的参考数据版本
- `contour.py` / `sampling.py` 可复现轮廓与等弧长采样实现
- `qa_validate.py`   B/D/E 接口和几何数据验证程序
- `QA_REPORT.md`     本次审计和验证结果
- `README.md`        本说明文件

## 3. 筛选规则（按计划执行）

- 仅保留侧视、单车、主体完整、轮廓可闭合的样本
- **镜像（-lt / sml2 等）不计入独立车辆**
- 不按重建效果挑选，固定清单后不删除
- 所有样本图像与 mask 尺寸完全对齐

## 4. 后续工作提示（A 职责）

- 目标 20 辆已完成；新增样本及排除理由见 provenance 文件
- 坐标归一化、闭合边处理、弧长采样由包根目录 `contour.py` / `sampling.py` 完成
- 与 D 对接时提供 sample_id、vehicle_group_id、逆变换参数等

## 5. 新增的 10 个车辆组

`354002-sml`, `354072-sml`, `car-pic111-sml`, `car-pic115-sml`,
`car-pic116-sml`, `car-pic117-sml`, `car-pic118-sml`, `car-pic119-sml`,
`car-pic120-sml`, `car-pic122-sml`。

`car-pic121-sml` 因行人遮挡导致车辆可见外轮廓被切断而排除。每个纳入车辆组的
`-lt` 镜像或 `sml2` 等配对版本均不计为独立车辆。

## 6. 引用建议

B. Leibe, A. Leonardis and B. Schiele. Combined object categorization and segmentation with an implicit shape model. Workshop on Statistical Learning in Computer Vision, 2004.

PASCAL Object Recognition Database Collection – TU Darmstadt Database.
