grammar MerlinTSE_GPL_txt_m_c6_m_c10
Edge_m_c10 returns Edge: 'edge_m_c10' name=ID '{' ('neighbor' neighbor=[Vertex:ID])? 'weight' weight=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
