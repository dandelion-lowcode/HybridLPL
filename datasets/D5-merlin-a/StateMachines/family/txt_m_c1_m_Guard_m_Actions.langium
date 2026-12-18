grammar MerlinA_StateMachines_txt_m_c1_m_Guard_m_Actions
ImmediateTransition_m_Guard_m_Actions returns ImmediateTransition: 'immediateTransition_m_Guard_m_Actions' '{' 'src' src=[AbstractState:ID] 'tar' tar=[AbstractState:ID] 'guard' guard=STRING 'actions' actions=STRING '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
