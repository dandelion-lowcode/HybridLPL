grammar CaponePL_Networking_txt_Base
Network returns Network: 'network' '{' '}';
Node returns Node: 'node' name=ID '{' '}';
Message returns Message: 'message' '{' 'from' from=[Node:ID] 'to' to=[Node:ID] 'at' at=[Node:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
