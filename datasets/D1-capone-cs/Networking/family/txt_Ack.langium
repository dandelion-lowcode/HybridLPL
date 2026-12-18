grammar CaponeCS_Networking_txt_Ack
Message_Ack returns Message: 'message' from=[Node:ID] '=>' to=[Node:ID] 'at' at=[Node:ID] 'ack' isAck=BOOLEAN;
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
