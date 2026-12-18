grammar MerlinTSE_GPL_txt_m_StronglyConnected
Vertex_m_StronglyConnected returns Vertex: 'vertex_m_StronglyConnected' name=ID '{' 'visited' visited=BOOLEAN 'finishTime' finishTime=INT 'strongComponentNumber' strongComponentNumber=INT '}';
FinishTimeWorkSpace returns FinishTimeWorkSpace: 'finishTimeWorkSpace' '{' 'FinishCounter' FinishCounter=INT '}';
WorkSpaceTranspose returns WorkSpaceTranspose: 'workSpaceTranspose' '{' 'SCCCounter' SCCCounter=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
