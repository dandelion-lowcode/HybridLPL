grammar MerlinTSE_GPL_txt_m_WeightedOnlyVertices
Vertex_m_WeightedOnlyVertices returns Vertex: 'vertex_m_WeightedOnlyVertices' name=ID '{' 'visited' visited=BOOLEAN ('weightsList' weightsList+=INT (',' weightsList+=INT)*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
