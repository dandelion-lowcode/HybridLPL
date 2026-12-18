grammar MerlinTSE_GPL_txt_m_MSTKruskal
Vertex_m_MSTKruskal returns Vertex: 'vertex_m_MSTKruskal' name=ID '{' 'visited' visited=BOOLEAN ('neighbors' neighbors+=[Neighbor:ID] (',' neighbors+=[Neighbor:ID])*)? ('representative' representative=[Vertex:ID])? ('members' members+=[Vertex:ID] (',' members+=[Vertex:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
