grammar MerlinTSE_GPL_txt_m_WeightedWithNeighbors
Neighbor_m_WeightedWithNeighbors returns Neighbor: 'neighbor_m_WeightedWithNeighbors' name=ID '{' 'weight' weight=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
