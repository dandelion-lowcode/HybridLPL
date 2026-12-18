grammar MerlinA_StateMachines_txt_m_EntryAction_m_ExitAction
State_m_EntryAction_m_ExitAction returns State: 'state_m_EntryAction_m_ExitAction' name=ID '{' 'entryAction' entryAction=STRING 'exitAction' exitAction=STRING '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
