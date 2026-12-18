grammar CaponePL_Automata_txt_Input
Automaton_Input returns Automaton: 'automaton_Input' '{' ('states' states+=[State:ID] (',' states+=[State:ID])*)? ('transitions' transitions+=[Transition:ID] (',' transitions+=[Transition:ID])*)? ('acceptanceCondition' acceptanceCondition=ACCEPTANCEKIND_LITERAL)? 'input' input=[InputElement:ID] '}';
Transition_Input returns Transition: 'transition_Input' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'input' input=[Symbol:ID] '}';
InputElement returns InputElement: 'inputElement' name=ID '{' 'symbol' symbol=[Symbol:ID] ('next' next=[InputElement:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal ACCEPTANCEKIND_LITERAL: /(Finite|Infinite|Probabilistic)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
