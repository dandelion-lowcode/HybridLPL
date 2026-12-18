grammar MerlinA_PetriNets_txt_m_Reset
Transition_m_Reset returns Transition: 'transition_m_Reset' name=ID '{' ('reset' reset+=[Place:ID] (',' reset+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
