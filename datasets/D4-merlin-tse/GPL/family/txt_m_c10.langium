grammar MerlinTSE_GPL_txt_m_c10
Vertex_m_c10 returns Vertex: 'vertex_m_c10' name=ID '{' 'visited' visited=BOOLEAN ('adjacentNeighbors' adjacentNeighbors+=[Neighbor:ID] (',' adjacentNeighbors+=[Neighbor:ID])*)? '}';
Neighbor_m_c10 returns Neighbor: 'neighbor_m_c10' name=ID '{' ('neighbor' neighbor=[Vertex:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
