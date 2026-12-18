grammar CaponePL_Networking_txt_CommFailures
Link_CommFailures returns Link: 'link_CommFailures' '{' ('from' from+=[Node:ID] (',' from+=[Node:ID])*)? ('to' to+=[Node:ID] (',' to+=[Node:ID])*)? ('lossProb' lossProb=NUMBER)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
