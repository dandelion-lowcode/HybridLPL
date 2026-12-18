grammar CaponePL_Networking_txt_RichLink
Link returns Link: 'link' '{' ('from' from+=[Node:ID] (',' from+=[Node:ID])*)? ('to' to+=[Node:ID] (',' to+=[Node:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
