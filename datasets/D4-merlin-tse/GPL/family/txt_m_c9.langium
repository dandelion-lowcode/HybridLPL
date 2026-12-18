grammar MerlinTSE_GPL_txt_m_c9
Vertex_m_c9 returns Vertex: 'vertex_m_c9' name=ID '{' 'visited' visited=BOOLEAN ('neighbors' neighbors+=[Neighbor:ID] (',' neighbors+=[Neighbor:ID])*)? '}';
Graph_m_c9 returns Graph: 'graph_m_c9' name=ID '{' ('vertices' vertices+=[Vertex:ID] (',' vertices+=[Vertex:ID])*)? ('isDirected' isDirected=BOOLEAN)? ('edges' edges+=[Edge:ID] (',' edges+=[Edge:ID])*)? '}';
Neighbor_m_c9 returns Neighbor: 'neighbor_m_c9' name=ID '{' ('end' end=[Vertex:ID])? ('edge' edge=[Edge:ID])? '}';
Edge_m_c9 returns Edge: 'edge_m_c9' name=ID '{' ('end' end=[Vertex:ID])? ('edge' edge=[Edge:ID])? ('start' start=[Vertex:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
