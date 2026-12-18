grammar CaponePL_Automata_txt_Output
Automaton_Output returns Automaton: 'automaton_Output' '{' ('states' states+=[State:ID] (',' states+=[State:ID])*)? ('transitions' transitions+=[Transition:ID] (',' transitions+=[Transition:ID])*)? ('acceptanceCondition' acceptanceCondition=ACCEPTANCEKIND_LITERAL)? 'output' output=[OutputElement:ID] '}';
Transition_Output returns Transition: 'transition_Output' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'output' output=[Symbol:ID] '}';
OutputElement returns OutputElement: 'outputElement' name=ID '{' 'symbol' symbol=[Symbol:ID] ('prev' prev=[OutputElement:ID])? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal ACCEPTANCEKIND_LITERAL: /(Finite|Infinite|Probabilistic)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
