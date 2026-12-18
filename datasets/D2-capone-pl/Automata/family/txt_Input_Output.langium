grammar CaponePL_Automata_txt_Input_Output
Automaton_Input_Output returns Automaton: 'automaton_Input_Output' '{' ('states' states+=[State:ID] (',' states+=[State:ID])*)? ('transitions' transitions+=[Transition:ID] (',' transitions+=[Transition:ID])*)? ('acceptanceCondition' acceptanceCondition=ACCEPTANCEKIND_LITERAL)? 'input' input=[InputElement:ID] 'output' output=[OutputElement:ID] '}';
Transition_Input_Output returns Transition: 'transition_Input_Output' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'input' input=[Symbol:ID] 'output' output=[Symbol:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal ACCEPTANCEKIND_LITERAL: /(Finite|Infinite|Probabilistic)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
