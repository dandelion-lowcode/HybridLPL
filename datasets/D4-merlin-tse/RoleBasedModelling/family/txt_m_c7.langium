grammar MerlinTSE_RoleBasedModelling_txt_m_c7
Fulfillment_m_c7 returns Fulfillment: 'fulfillment_m_c7' name=ID '{' 'filled' filled=[AbstractRole:ID] 'fillerNType' fillerNType=[NaturalType:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
