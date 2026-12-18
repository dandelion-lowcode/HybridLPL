grammar CaponePL_Networking_txt_TimeStamped
Message_TimeStamped returns Message: 'message_TimeStamped' '{' 'from' from=[Node:ID] 'to' to=[Node:ID] 'at' at=[Node:ID] ('size' size=INT)? ('timeStamp' timeStamp=NUMBER)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
