grammar MerlinTSE_GPL_txt_m_Number
Vertex_m_Number returns Vertex: 'vertex_m_Number' name=ID '{' 'visited' visited=BOOLEAN 'VertexNumber' VertexNumber=INT '}';
NumberWorkSpace returns NumberWorkSpace: 'numberWorkSpace' '{' 'vertexCounter' vertexCounter=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
