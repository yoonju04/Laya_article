function parity_minmax(d, m)
  load_system(fullfile(d,[m '.mdl']));
  b = find_system(m,'SearchDepth',1,'BlockType','MinMax');
  for k=1:numel(b), dp = get_param(b{k},'DialogParameters'); fprintf('%s Function=%s Inputs=%s params:%s\n', b{k}, get_param(b{k},'Function'), get_param(b{k},'Inputs'), strjoin(fieldnames(dp)',' ')); end
  r = find_system(m,'SearchDepth',1,'BlockType','RelationalOperator');
  if ~isempty(r), dp = get_param(r{1},'DialogParameters'); fprintf('RelOp params: %s | OutDataTypeStr=%s\n', strjoin(fieldnames(dp)',' '), get_param(r{1},'OutDataTypeStr')); end
  l = find_system(m,'SearchDepth',1,'BlockType','Lookup_n-D'); l2 = find_system(m,'SearchDepth',1,'BlockType','Lookup');
  fprintf('Lookup_n-D %d, Lookup %d\n', numel(l), numel(l2));
  all = find_system(m,'SearchDepth',1,'Type','Block'); bt = cellfun(@(x) get_param(x,'BlockType'), all, 'UniformOutput', false);
  fprintf('block types: %s\n', strjoin(unique(bt)',' '));
  close_system(m,0);
end
