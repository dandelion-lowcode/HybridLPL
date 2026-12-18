grammar MerlinTSE_GraphAlgorithms_txt_Base
Graph returns Graph: 'graph' '{' '}';
Node returns Node: 'node' '{' '}';
Edge returns Edge: 'edge' '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
