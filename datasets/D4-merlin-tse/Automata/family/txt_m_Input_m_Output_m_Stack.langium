grammar MerlinTSE_Automata_txt_m_Input_m_Output_m_Stack
Transition_m_Input_m_Output_m_Stack returns Transition: 'transition_m_Input_m_Output_m_Stack' name=ID '{' 'from' from=[State:ID] 'to' to=[State:ID] 'input' input=[Symbol:ID] 'output' output=[Symbol:ID] 'stackCheck' stackCheck=[Symbol:ID] 'stackPush' stackPush+=[Symbol:ID] (',' stackPush+=[Symbol:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
