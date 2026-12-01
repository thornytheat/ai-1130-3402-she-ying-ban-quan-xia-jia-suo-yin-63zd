# 摄影版权下架索引 · 业务规格

合并版权版本与撤销公告，建立面向不同销售区的检索词典，满足可见性审查才签发快照。

图片社目录值班员使用 `result.decision` 处理新闻图片授权公告。最终交付为可交付给图片搜索的版权受限代际快照。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### notice_window

按公告可见时点截取发布输入并分离未来版本。

输入字段 `cutoff`、`notices`。
  
对账字段 `eligible_notices.0.key`、`future_notices`。

### rights_revision

版权按版次决定；撤销公告按销售区生效，重复的最高版次内容不一致时只隔离争议销售区。

输入字段 `eligible_notices`。
  
对账字段 `active_photos.0.rev`、`withdrawn_photos`、`disputed_photos`。

- 公告点名的销售区从该图片的可售市场中移除；未点名的销售区仍按最新授权保留。
- 未点名任何销售区的撤销公告沿用旧式含义，撤回该图片当时已授权的全部销售区。
- 同一版次对某一销售区去留说法不一时，仅该销售区不可售；仍有明确授权的其他销售区继续下发。
- 所有销售区都被点名的撤回清除后，整张图片进入 `withdrawn_photos`，不再保留在任何销售区。
- 全部销售区均无明确授权且存在争议时，整张图片进入 `disputed_photos`，不再出现在任何销售区。
- 同一公告重复出现时按销售区去重，不新增图片或词项，也不产生重复记录。

### caption_terms

按图片说明文字构建去重词项，保留授权市场和版次供分市场过滤。

输入字段 `active_photos`。
  
对账字段 `caption_rows.0.terms`、`unsearchable`。

### territory_postings

先应用销售区授权，再为该销售区写去重倒排记录。

输入字段 `caption_rows`、`market`。
  
对账字段 `hidden`、`market_keys`、`postings.1.term`。

### release_manifest

只有没有争议且覆盖业务常用词的代际才能切换目录。

输入字段 `postings`、`indexed_terms`、`required`、`disputed_photos`、`generation`、`market`。
  
对账字段 `decision`、`handoff.market`、`handoff.previous_readable`。
