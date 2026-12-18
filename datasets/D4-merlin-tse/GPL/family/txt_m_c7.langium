grammar MerlinTSE_GPL_txt_m_c7
Vertex_m_c7 returns Vertex: 'vertex_m_c7' name=ID '{' 'visited' visited=BOOLEAN ('adjacentVertices' adjacentVertices+=[Vertex:ID] (',' adjacentVertices+=[Vertex:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
