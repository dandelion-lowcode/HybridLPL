grammar CaponeCS_Networking_txt_Base
// the network's nodes, messages, and links are attached blocks
Network returns Network: 'network';
Node returns Node: 'node' name=ID 'end';
Message returns Message: 'message' from=[Node:ID] '=>' to=[Node:ID] 'at' at=[Node:ID];
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
