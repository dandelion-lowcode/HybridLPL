grammar MerlinTSE_GraphAlgorithms_txt_m_Weights
Edge_m_Weights returns Edge: 'edge_m_Weights' '{' 'weight' weight=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
