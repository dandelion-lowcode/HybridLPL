grammar CaponePL_GPL_txt_Undirected
Edge_Undirected returns Edge: 'edge_Undirected' '{' 'connections' connections+=[Node:ID] (',' connections+=[Node:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
