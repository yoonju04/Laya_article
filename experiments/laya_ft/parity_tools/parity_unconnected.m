% list block input ports with no source line, per model in models.txt -> <m>_UNCONN.txt
function parity_unconnected(d)
  names = strsplit(strtrim(fileread(fullfile(d,'models.txt'))));
  for i = 1:numel(names)
    m = names{i}; if isempty(m), continue; end
    load_system(fullfile(d,[m '.mdl']));
    bl = find_system(m,'SearchDepth',1,'Type','Block');
    fid = fopen(fullfile(d,[m '_UNCONN.txt']),'w'); n = 0;
    for k = 1:numel(bl)
      b = bl{k}; if strcmp(b,m), continue; end
      pc = get_param(b,'PortConnectivity');
      for p = 1:numel(pc)
        if isempty(pc(p).DstBlock) && ~isempty(pc(p).SrcBlock) && all(pc(p).SrcBlock == -1)
          fprintf(fid,'%s|in %s\n', get_param(b,'Name'), pc(p).Type); n = n + 1;
        end
      end
    end
    fclose(fid); fprintf('%s unconnected inputs: %d\n', m, n);
    close_system(m,0);
  end
end
