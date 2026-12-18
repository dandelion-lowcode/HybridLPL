grammar MerlinA_StateMachines_txt_m_Events_m_Guard_m_Actions
EventTransition_m_Guard_m_Actions returns EventTransition: 'eventTransition_m_Guard_m_Actions' '{' 'src' src=[AbstractState:ID] 'tar' tar=[AbstractState:ID] 'guard' guard=STRING 'actions' actions=STRING 'event' event=STRING '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
