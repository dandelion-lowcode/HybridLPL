grammar MerlinTSE_GraphAlgorithms_txt_m_c1
Edge_m_c1 returns Edge: 'edge_m_c1' '{' 'src' src=[Node:ID] 'tar' tar=[Node:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
