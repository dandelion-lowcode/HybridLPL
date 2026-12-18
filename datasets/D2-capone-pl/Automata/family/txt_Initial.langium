grammar CaponePL_Automata_txt_Initial
State_Initial returns State: 'state_Initial' name=ID '{' ('isInitial' isInitial=BOOLEAN)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
