grammar MerlinTSE_GPL_txt_m_Connected
Vertex_m_Connected returns Vertex: 'vertex_m_Connected' name=ID '{' 'visited' visited=BOOLEAN 'componentNumber' componentNumber=INT '}';
RegionWorkSpace returns RegionWorkSpace: 'regionWorkSpace' '{' 'counter' counter=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
