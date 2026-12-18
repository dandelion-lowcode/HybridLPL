grammar MerlinTSE_StateMachines_txt_m_Executable
FSM_m_Executable returns FSM: 'fSM_m_Executable' '{' 'current' current=[State:ID] '}';
Initial returns Initial: 'initial' name=ID '{' '}';
Final returns Final: 'final' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
