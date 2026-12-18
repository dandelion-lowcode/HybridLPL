grammar CaponePL_GPL_txt_Directed
Edge_Directed returns Edge: 'edge_Directed' '{' 'src' src=[Node:ID] 'tar' tar=[Node:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
