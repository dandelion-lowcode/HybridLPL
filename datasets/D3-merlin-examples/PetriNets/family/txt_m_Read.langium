grammar MerlinEx_PetriNets_txt_m_Read
Transition_m_Read returns Transition: 'transition_m_Read' '{' ('ins' ins+=[Place:ID] (',' ins+=[Place:ID])*)? ('outs' outs+=[Place:ID] (',' outs+=[Place:ID])*)? ('read' read+=[Place:ID] (',' read+=[Place:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
