grammar MerlinTSE_GPL_txt_Base
EdgeIfc returns EdgeIfc: 'edgeIfc' '{' '}';
EdgeIter returns EdgeIter: 'edgeIter' '{' '}';
NeighborIfc returns NeighborIfc: 'neighborIfc' '{' '}';
VertexIter returns VertexIter: 'vertexIter' '{' '}';
Vertex returns Vertex: 'vertex' name=ID '{' 'visited' visited=BOOLEAN '}';
Graph returns Graph: 'graph' name=ID '{' ('vertices' vertices+=[Vertex:ID] (',' vertices+=[Vertex:ID])*)? ('isDirected' isDirected=BOOLEAN)? '}';
WorkSpace returns WorkSpace: 'workSpace' '{' '}';
Main returns Main: 'main' '{' 'g' g=[Graph:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
