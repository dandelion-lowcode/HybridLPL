grammar CaponePL_Automata_txt_Stack_Lambda
LambdaTransition_Stack returns LambdaTransition: 'lambdaTransition_Stack' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'stackCheck' stackCheck=[Symbol:ID] ('stackPush1' stackPush1=[Symbol:ID])? ('stackPush2' stackPush2=[Symbol:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
