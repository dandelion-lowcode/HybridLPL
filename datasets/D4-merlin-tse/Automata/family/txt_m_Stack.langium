grammar MerlinTSE_Automata_txt_m_Stack
Automaton_m_Stack returns Automaton: 'automaton_m_Stack' '{' ('states' states+=[State:ID] (',' states+=[State:ID])*)? ('transitions' transitions+=[Transition:ID] (',' transitions+=[Transition:ID])*)? 'initialStackSymbol' initialStackSymbol=[Symbol:ID] '}';
Transition_m_Stack returns Transition: 'transition_m_Stack' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'stackCheck' stackCheck=[Symbol:ID] 'stackPush' stackPush+=[Symbol:ID] (',' stackPush+=[Symbol:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
