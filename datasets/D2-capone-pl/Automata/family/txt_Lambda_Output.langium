grammar CaponePL_Automata_txt_Lambda_Output
LambdaTransition_Output returns LambdaTransition: 'lambdaTransition_Output' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'output' output=[Symbol:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
