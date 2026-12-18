grammar MerlinEx_Graph_txt_m_c5
Edge_m_c5 returns Edge: 'edge_m_c5' '{' 'ends' ends+=[Node:ID] (',' ends+=[Node:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
