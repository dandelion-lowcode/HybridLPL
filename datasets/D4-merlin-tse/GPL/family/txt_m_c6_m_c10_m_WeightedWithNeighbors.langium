grammar MerlinTSE_GPL_txt_m_c6_m_c10_m_WeightedWithNeighbors
Edge_m_c10_m_WeightedWithNeighbors returns Edge: 'edge_m_c10_m_WeightedWithNeighbors' name=ID '{' ('neighbor' neighbor=[Vertex:ID])? 'weight' weight=INT 'weight' weight=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
