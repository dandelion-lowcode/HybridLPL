grammar MerlinA_StateMachines_txt_m_EntryAction
State_m_EntryAction returns State: 'state_m_EntryAction' name=ID '{' 'entryAction' entryAction=STRING '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
