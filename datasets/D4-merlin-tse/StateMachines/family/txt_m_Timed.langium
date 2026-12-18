grammar MerlinTSE_StateMachines_txt_m_Timed
State_m_Timed returns State: 'state_m_Timed' name=ID '{' ('time' time=NUMBER)? '}';
Initial_m_Timed returns Initial: 'initial_m_Timed' name=ID '{' ('time' time=NUMBER)? '}';
Final_m_Timed returns Final: 'final_m_Timed' name=ID '{' ('time' time=NUMBER)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
