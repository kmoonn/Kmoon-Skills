# 脚本输入与复用

运行：`python scripts/assess.py --config <本年度配置.json> --input <规范化数据.json> --output <结果.json>`。使用当前环境提供的Python，不在技能中硬编码运行时版本路径。

配置示例见 `assets/profile-2026.json`。复制为新年度配置，更新year/cutoff/periods/units/aliases及overrides；清除上一年度的提交确认和办结确认。`units[].periods`省略时采用全局periods；新设、免报等单位显式覆盖。`meeting_weights`两项之和必须1。`units[].type`为administrative或teaching；不按单位名称中是否含“学院”猜测类别。

今年的Excel实例在 `assets/考核结果统计表2026_参考模板.xlsx`：主表Sheet1保留今年已核对的结果及详细过程；重算参数页放置会议均值和独立计算底稿；另有新设学院周次核对、本次调整依据。复用时先另存新年度工作副本，再按新数据重建输入和周次，不覆盖这个历史实例，不把其历史提交记录视为新年度已提交。

输入对象字段：
- meetings：每项含id、assigned_at、due_at、responsibility_codes列表、percent、status。可附source等来源信息；同ID不同业务字段报错。缺少日期、责任未归集会写入issues，不算作已确认正式分数。
- reports：id、unit_code、term、start_week、end_week。term须与配置一致，例如2026-2027-1。
- details：report_id、plan、summary。关联重点字段可以保留在原始表，但脚本不使用它。

按原表字段规范化：会议第1列任务ID、第4列责任单位（逗号分隔的外层责任列表，不拆开括号内顿号）、第6列完成率、第7列状态、第10列交办时间、第13列计划完成；周报事项第1列报告ID、第3列单位、第4列学期周次；每周计划第1列报告ID、第2列计划、第3列小结。读取时优先依据实际表头确认，勿机械依赖列号。

先完成名称映射及排除，unknown不能默默丢弃。将教学科研责任代码也保留在规范化meetings中，脚本会按类别忽略；未知代码会提示。周报导出虽含任意多条明细，分值只依提交周数，单栏空白不扣分。内容判定去除纯空白；HTML格式是否为空须在适配层规范化并保留原值。

overrides.completed是任务ID＋unit_code＋reason；overrides.submitted是unit_code＋term＋week＋reason。只覆盖对应责任或对应有效周，重复执行不叠加。未指定具体周且存在多个缺周的确认，不应强行写成某一周；先确认或另作清晰台账后调整配置。

输出JSON包括unit_results（已提交周/分母、N/C/R、Q/F、会议分、周报分、最终分）、averages、scope_audit、issues、provisional。issues非空时标为待核试算，不把有疑点结果标为正式年终成绩。无会议样本时无任务单位会议均值为null，需要用户确定补充办法；不得自动赠满分或零分。

Excel编制时以JSON作独立复算校验，计算过程尽量用原生公式关联原始数据。除非用户要求静态结果，不只粘贴分数。更新已有文件时保留输入、样式、原确认记录及用户改动；参数和中间底稿放在独立sheet，均值只引用实际有任务单位的实际分，避免循环。新设单位“分母14”必须配套“仅取该学期14周”的分子。
