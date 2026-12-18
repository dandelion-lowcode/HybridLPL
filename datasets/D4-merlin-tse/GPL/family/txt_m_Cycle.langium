grammar MerlinTSE_GPL_txt_m_Cycle
Vertex_m_Cycle returns Vertex: 'vertex_m_Cycle' name=ID '{' 'visited' visited=BOOLEAN 'VertexCycle' VertexCycle=INT 'VertexColor' VertexColor=INT '}';
CycleWorkSpace returns CycleWorkSpace: 'cycleWorkSpace' '{' 'AnyCycles' AnyCycles=BOOLEAN 'count' count=INT 'isDirected' isDirected=BOOLEAN ('vertices' vertices+=[Vertex:ID] (',' vertices+=[Vertex:ID])*)? 'WHITE' WHITE=INT 'GRAY' GRAY=INT 'BLACK' BLACK=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
