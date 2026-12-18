grammar CaponePL_Networking_txt_SimpleLink
Node_SimpleLink returns Node: 'node_SimpleLink' name=ID '{' ('linkedTo' linkedTo+=[Node:ID] (',' linkedTo+=[Node:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
