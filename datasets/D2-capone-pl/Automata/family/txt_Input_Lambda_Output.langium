grammar CaponePL_Automata_txt_Input_Lambda_Output
LambdaTransition_Input_Output returns LambdaTransition: 'lambdaTransition_Input_Output' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'input' input=[Symbol:ID] 'output' output=[Symbol:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
