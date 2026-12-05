"""风险模型 V1 的固定因子顺序、输出 Schema 与布局身份。"""

import pyarrow as pa

LAYOUT_VERSION = "RISK_CNE5_SW1_V1"
STYLES = ("size", "nl_size", "beta", "momentum", "res_vol", "liquidity", "btop", "ep_ttm", "div_yield")
INDUSTRIES = tuple(f"{code}.SI" for code in (
    "801010", "801030", "801040", "801050", "801080", "801110", "801120", "801130",
    "801140", "801150", "801160", "801170", "801180", "801200", "801210", "801230",
    "801710", "801720", "801730", "801740", "801750", "801760", "801770", "801780",
    "801790", "801880", "801890", "801950", "801960", "801970", "801980"))
FACTORS = ("market", *INDUSTRIES, *STYLES)


def _schema(strings=(), booleans=(), integers=(), floats=(), nullable=()):
    fields = [(n, pa.string()) for n in strings] + [(n, pa.bool_()) for n in booleans]
    fields += [(n, pa.int64()) for n in integers] + [(n, pa.float64()) for n in floats]
    return pa.schema([pa.field(n, t, nullable=n in nullable) for n, t in fields])


# 分区日期不写入物理文件；View 将其固定解析为 DATE。
SCHEMAS = {
    "exposures": _schema(("ts_code", "sw_l1_code"), ("in_est_universe",),
                         floats=("circ_mv", "wls_weight", *STYLES)),
    "factor_returns": _schema(("factor_name", "factor_group"),
                             floats=("factor_return", "t_stat", "vif", "industry_cap_share"),
                             nullable=("vif", "industry_cap_share")),
    "specific_returns": _schema(("ts_code",), ("in_est_universe_prev",),
                               floats=("raw_return", "factor_predicted_return", "specific_return")),
    "daily_diagnostics": _schema(integers=("sse_szse_traded_rows", "cov_count", "est_count",
                                "reg_sample_count", "specific_count", "excluded_no_industry",
                                "excluded_invalid_mv_or_price"),
                                floats=("r2_wls", "adj_r2_wls", "rmse_wls", "max_style_vif")),
}
# 输出列顺序与提案字段列表一致，构造函数内部的类型分组不成为消费契约。
SCHEMAS['exposures'] = pa.schema([SCHEMAS['exposures'].field(n) for n in (
    'ts_code','in_est_universe','sw_l1_code','circ_mv','wls_weight',*STYLES)])
