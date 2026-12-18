grammar CaponePL_Automata_txt_Probability
Transition_Probability returns Transition: 'transition_Probability' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] ('probability' probability=NUMBER)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
