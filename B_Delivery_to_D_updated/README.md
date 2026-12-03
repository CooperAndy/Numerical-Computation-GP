# B 到 D 更新交付包

交付日期为 2026-11-27，输入采用队友 A 的 A_Delivery_updated。
本包覆盖全部 20 个样本的 m=16、32、64、128、256 五档结果，共 100 条曲线，包括原有样本的 50 条和新增样本的 50 条。具体样本 ID 与输入文件 SHA-256 见 delivery_manifest.json。

## 结果读取

outputs/curves/ 下有 100 个 .npy 和 100 个同名 .json。
.npy 是 float64、形状为 (4096, 2) 的曲线数组，列顺序为 (x, y)，单位为原图像素。原点在左上角，x 向右、y 向下。直接叠图或光栅化即可，无需再做逆变换。
参数网格为 t_j = j / 4096，j 从 0 到 4095，周期为 1。首点只保存一次，构造闭合折线时要连接最后一点与第一点。

每个 JSON 包含 sample_id、vehicle_group_id、m、q、solver、坐标约定、变换参数、A 的参考文件路径，以及该曲线的数值验证。参考文件路径相对于 A_Delivery_updated 或其 reference_v2 目录，字段名有具体说明。
归一化坐标可用 (xy - [x_c, y_c]) / D 得到，保留 y 向下的坐标约定。
本包 q 网格按参数等距。D 按项目计划计算等弧长轮廓距离时，还需对闭合折线做等弧长重采样。
D 的原图、参考外轮廓和 IoU 参考掩膜分别使用 A 完整更新包的 images/、reference_v2/contours/、reference_v2/masks_ext/。

## 验证文件

outputs/validation_summary.json 汇总所有 100 组验证。
每组有 PA-LU 分解残差、两列系数系统残差和后向误差、节点误差、所有区间接点及周期接缝的 C0/C1/C2 左右极限差。
验证在归一化坐标下计算，导数对参数 t 求取。常数坐标的零分母后向误差记为 null，同时检查残差为零。
verification/b_core_e0.txt 保留本次运行的手算例和 SciPy 独立对照结果。

## 复跑

在解压后包含 src 和 experiments 的目录运行。已用 Python 3.12.3、NumPy 1.26.4、SciPy 1.13.1 验证。重建仅需 NumPy，E0 的独立对照另需 SciPy。

~~~powershell
python -m pip install -r requirements.txt
python -B -m experiments.reconstruct_for_d --a-delivery A_Delivery_updated --output reproduced
python -B -m tests.verify_b_core
~~~

随包 A_Delivery_updated/ 包含清单、采样节点、坐标变换和来源说明，足以独立复跑 B 的重建。A 的完整更新包提供图像及几何参考数据。
源码在 src/periodic_spline.py、src/linear_system.py，重建脚本在 experiments/reconstruct_for_d.py。
OpenAI Codex 协助编写数值核心、重建脚本和验证，源文件包含对应说明。

