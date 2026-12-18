grammar MerlinEx_ComponentLang_txt_m_InputOutputAutomata
IOAutomaton returns IOAutomaton: 'iOAutomaton' '{' ('states' states+=[State:ID] (',' states+=[State:ID])*)? '}';
State returns State: 'state' name=ID '{' ('isInitial' isInitial=BOOLEAN)? '}';
Transition returns Transition: 'transition' '{' ('guard' guard=[Guard:ID])? ('src' src=[State:ID])? ('tar' tar=[State:ID])? '}';
JavaExpression returns JavaExpression: 'javaExpression' name=ID '{' ('expression' expression=STRING)? ('returnType' returnType=STRING)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
