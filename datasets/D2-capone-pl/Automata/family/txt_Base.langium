grammar CaponePL_Automata_txt_Base
Automaton returns Automaton: 'automaton' '{' ('states' states+=[State:ID] (',' states+=[State:ID])*)? ('transitions' transitions+=[Transition:ID] (',' transitions+=[Transition:ID])*)? ('acceptanceCondition' acceptanceCondition=ACCEPTANCEKIND_LITERAL)? '}';
Alphabet returns Alphabet: 'alphabet' '{' '}';
Symbol returns Symbol: 'symbol' name=ID '{' '}';
Transition returns Transition: 'transition' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] '}';
State returns State: 'state' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal ACCEPTANCEKIND_LITERAL: /(Finite|Infinite|Probabilistic)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
