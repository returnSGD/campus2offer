# 把经历变成证据

> 仓库保留书稿、实际引用的插图、构建配置，以及仓库说明、维护规范和 Issue／PR 模板。独立案例整理、工具模板、原始采访和审读材料仅在本地留存；可公开的案例与工具内容直接写入书稿。

![Build PDF](https://github.com/returnSGD/campus2offer/actions/workflows/build.yml/badge.svg)

**计算机学生的四年规划与求职实战**（工作稿 v1.0）

> 把学习变成证据，把选择变成实验，把工作变成下一次选择的起点。

## 下载

- **最新编译版（PDF）**：[Releases · latest](https://github.com/returnSGD/campus2offer/releases/latest)
- PDF 按北京时间的发布日期命名，例如 `campus2offer-20261202.pdf`；同日后续版本追加时间与短提交号。固定入口仍是上面的 `latest` 页面，页面正文明确链接最新版 PDF。
- **历史版本与下载统计**：历史 PDF 均保留在该发布页的附件中；[分版本下载统计 JSON](https://github.com/returnSGD/campus2offer/releases/download/latest/campus2offer-downloads.json)在每次发布或手动运行工作流时刷新。

**仓库不跟踪整本书的 PDF，编译所需的插图 PDF 保留。** 书稿或构建相关文件合并到 `main` 后，CI 会重新编译、追加日期命名的 PDF，再更新 `latest` 页面；历史 PDF 不删除、不覆盖，同一提交重跑复用已经发布的附件。现存旧命名附件只改名，保留原计数。

累计下载次数只汇总仍保留的书稿 PDF，不包含源码 ZIP 和统计文件，是带更新时间的快照，不代表独立读者人数。早期被覆盖删除的 PDF 缺少完整计数，不包含在此累计值中。源码包仍提供当前版本；未发布的构建预览可在 Actions artifact 中查找。

这本书写给计算机大类的高中生、本科生和应届生：从选专业、看培养方案、做第一个真实项目，到写简历、面试、选 offer、入职前九十天。它不承诺 offer，只提供一套更可靠的工作方式——**先把问题说清楚，做一个成本可承受的实验，进入真实环境，记录结果，再根据证据调整方向**。

## 这本书里有什么

- **15 章正文**：起点（专业、时间轴、分叉口）→ 能力（工程、刷题、协作、代表作）→ 求职（岗位、企业、简历、面试、秋招）→ 现实（钱、心态、信息）→ 四份成长访谈 → 复盘
- **7 个附录**：四类读者的行动路线、冷启动通信脚本库、项目卡与成果账本、术语表、主题索引、来源与参考文献、留言板
- **可填写的工具**：方向实验卡（第 4.2 节）、JD 拆解表、Offer 权重表、项目卡与成果账本（附录 C）
- **带出处的数据与读法**：毕业生规模、行业工资、软件业收入等，说明统计对象和年份；脚注给出来源，附录区分全文、摘要和查阅入口
- **脱敏访谈**：第 14.1–14.4 节分别收录 A 的跨专业实践、B 的研究探索与申请窗口、C 的项目理解与实习、D 的研究兴趣与求职成本；第 14.5 节提取核对问题。采用受访者自述，标明核验边界，完整整理稿和原始转写不提交

## 怎么用这个仓库

| 目的一 | 看这里 |
|---|---|
| 直接读书 | [Releases · latest](https://github.com/returnSGD/campus2offer/releases/latest)（PDF 由 CI 自动发布） |
| 改书稿 | [把经历变成证据-初稿.tex](./把经历变成证据-初稿.tex)（XeLaTeX + ctexbook） |
| 参与贡献 | [CONTRIBUTING.md](./CONTRIBUTING.md) |
| 看改动记录 | [编辑说明.md](./编辑说明.md) |
| 改了内容要同步什么 | [维护指南.md](./维护指南.md) |

## 本地编译

需要 TeX Live 或 MiKTeX（含 XeLaTeX 与 ctex），中文字体为 SimSun / Times New Roman：

```bash
xelatex 把经历变成证据-初稿.tex
xelatex 把经历变成证据-初稿.tex   # 第二遍生成目录
```

## 欢迎 PR 的东西

- 真实、脱敏的案例（踩坑、复盘、面试追问）
- 简历 Before / After
- 书内的项目拆解、README 示例、压测与评测方法；完整代码可提供公开仓库链接
- 岗位与公司的公开信息整理
- 事实核对：数据过期、口径错误、链接失效

不要提交：广告、课程推销、未经授权的他人内容、无法追溯来源的数字。

案例、模板与岗位信息请修改主稿中的对应位置，独立辅助文件不加入仓库；新增编译依赖需同步更新 `.gitignore` 并验证可编译。具体范围见 [贡献指南](./CONTRIBUTING.md)。

## 许可

- 文字内容：[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh)（署名—非商业性使用—相同方式共享）
- 代码片段：MIT

## 联系

- X：[@sundayai_](https://x.com/sundayai_)
- 邮箱：sunday.xu@ttcadvisory.com
