grammar MerlinTSE_RoleBasedModelling_txt_m_c5
Fulfillment_m_c5 returns Fulfillment: 'fulfillment_m_c5' name=ID '{' 'filled' filled=[AbstractRole:ID] 'fillerType' fillerType=[Type:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
