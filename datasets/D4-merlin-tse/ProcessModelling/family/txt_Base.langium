grammar MerlinTSE_ProcessModelling_txt_Base
ProcessModel returns ProcessModel: 'processModel' '{' '}';
Task returns Task: 'task' name=ID '{' '}';
FlowEdge returns FlowEdge: 'flowEdge' '{' 'input' input=[Node:ID] 'output' output=[Node:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
