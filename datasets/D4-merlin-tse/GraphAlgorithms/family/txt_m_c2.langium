grammar MerlinTSE_GraphAlgorithms_txt_m_c2
Edge_m_c2 returns Edge: 'edge_m_c2' '{' 'src' src+=[Node:ID] (',' src+=[Node:ID])* 'tar' tar+=[Node:ID] (',' tar+=[Node:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
