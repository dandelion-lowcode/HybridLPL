grammar MerlinEx_PetriNets_txt_m_Priority
Transition_m_Priority returns Transition: 'transition_m_Priority' '{' ('ins' ins+=[Place:ID] (',' ins+=[Place:ID])*)? ('outs' outs+=[Place:ID] (',' outs+=[Place:ID])*)? 'priority' priority=NUMBER '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
