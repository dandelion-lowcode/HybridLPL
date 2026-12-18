grammar CaponePL_Networking_txt_Ack
Message_Ack returns Message: 'message_Ack' '{' 'from' from=[Node:ID] 'to' to=[Node:ID] 'at' at=[Node:ID] ('isAck' isAck=BOOLEAN)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
