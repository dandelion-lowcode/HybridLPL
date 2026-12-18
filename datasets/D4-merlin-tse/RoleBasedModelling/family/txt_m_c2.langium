grammar MerlinTSE_RoleBasedModelling_txt_m_c2
Fulfillment_m_c2 returns Fulfillment: 'fulfillment_m_c2' name=ID '{' 'filled' filled=[AbstractRole:ID] 'fillerPlayer' fillerPlayer=[Player:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
