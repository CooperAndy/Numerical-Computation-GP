# A Reference Data (v2) – 完整参考数据

**原始日期**: 2026-11-12  
**更新日期**: 2026-11-14  
**样本数**: 20（TU Darmstadt sideviews-cars，每个车辆组一个非镜像主视图）

## 文件说明

| 文件 | 格式 | 内容 |
|------|------|------|
| `contours/*_contour.npy` | (N, 2) float | 有序闭合外轮廓（像素坐标，首尾相同） |
| `masks_ext/*_mask_ext.png` | 灰度 PNG | 填孔后的外部参考区域（255=车体） |
| `nodes/*_nodes_xy_m{16,32,64,128,256}.npy` | (m, 2) | 等弧长采样节点（像素坐标） |
| `nodes/*_nodes_t_m{...}.npy` | (m,) | 对应参数 t ∈ [0, 1) |
| `nodes/*_transform.json` | JSON | 归一化参数：x_c, y_c, D, bbox |
| `manifest.csv` | CSV | 固定样本清单 |

## 归一化与逆变换

像素坐标 → 归一化：
\[
\tilde{x} = (x - x_c) / D, \quad \tilde{y} = (y - y_c) / D
\]

逆变换：
\[
x = \tilde{x} \cdot D + x_c, \quad y = \tilde{y} \cdot D + y_c
\]

其中 \(D\) 为 bbox 对角线长度。

## 使用示例

```python
import numpy as np, json
contour = np.load('contours/29000-sml_contour.npy')
xy = np.load('nodes/29000-sml_nodes_xy_m64.npy')
t = np.load('nodes/29000-sml_nodes_t_m64.npy')
with open('nodes/29000-sml_transform.json') as f:
    tf = json.load(f)
```

## 说明

- 轮廓由 Moore 邻域边界追踪得到，保证有序且闭合。
- 填孔采用边界洪水填充法，去除内部孔洞。
- 采样基于真实累计弧长均匀分布。
- 镜像样本已排除，不计入独立车辆。
- `reference_v2` 是更新包中唯一的 reference 版本；旧 `reference` 未放入更新包。
- 原有 10 个 v2 二进制 artifact 经审计后逐字节保留；新增 10 个按同一约定生成。
- `nodes_t` 精确为 `arange(m)/m`；`nodes_xy` 按闭合折线累计弧长插值。
