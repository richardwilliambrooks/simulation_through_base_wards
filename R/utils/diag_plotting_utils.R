# ------------------------------------------------------------------------------------------------
# Utility Functions for Plotting Graphs
# ------------------------------------------------------------------------------------------------

library(dplyr)
library(ggplot2)


box_plot_custom<-function(plot_data_df, cat, val, cat_pallete, plot_desc){
  
  plot_data_df[,'cat'] = plot_data_df[,cat]
  plot_data_df[,'val'] = plot_data_df[,val]
  
  box_plot_obj<-ggplot(plot_data_df, aes(x = cat, y = val, fill = cat)) + 
    geom_boxplot(alpha=1, outlier.size = 1)  +
    theme(axis.title.x=element_blank(),
          axis.title.y=element_blank(),
          axis.text.x = element_text(angle = 90, vjust = 0.5))+
    stat_summary(fun.y="mean", geom="point", shape=19, size=4, col="black") + 
    stat_summary(fun.y="p10", geom="point", shape=3, size=4, col="black") + 
    stat_summary(fun.y="p90", geom="point", shape=3, size=4, col="black") +
    ggtitle (plot_desc) +
    theme(legend.position="none")
  
  if (length(cat_pallete)>0){
    box_plot_obj = box_plot_obj + scale_fill_manual(values = cat_pallete)
  }
  
  return(box_plot_obj)
}

dist_plot_custom<-function(plot_data_df, cat, val, cat_pallete, plot_desc){
  
  plot_data_df[,'cat'] = plot_data_df[,cat]
  plot_data_df[,'val'] = plot_data_df[,val]
  
  dist_plot_obj = ggplot(plot_data_df, aes(x = val, colour = cat)) + 
    geom_density(adjust=1, na.rm = TRUE) +
    scale_colour_manual(values = cat_pallete) +
    ggtitle (plot_desc) +
    theme(legend.position="right")
  
  return(dist_plot_obj)
}

heat_map_custom<-function(plot_data_df, cat, group, val, 
                          heat_map_palette, heat_map_split,
                          round_dp = 0){
  
  plot_data_df[,'cat'] = plot_data_df[,cat]
  plot_data_df[,'group'] = plot_data_df[,group]
  plot_data_df[,'val'] = plot_data_df[,val]
  
  heat_map_plot_obj<-ggplot(plot_data_df, aes(y = cat, x = group, fill = val)) + 
    geom_tile(color = "gray", linewidth = 1)  + 
    geom_text(aes(label = round(val,round_dp))) + 
    scale_fill_gradientn(colors = heat_map_palette, values = heat_map_split)+
    theme(axis.title.x=element_blank(),
          axis.title.y=element_blank(),
          legend.position="none")
  
  return (heat_map_plot_obj)
}


slot_occupancy_heat_map <- function(df, plot_title, plot_palette)
{
  slot_occupancy_heat_map<-ggplot(df, aes(Snap_Date, Snap_Hour)) +
    geom_tile(aes(fill = cat),
              colour = "lightgray") + 
    scale_fill_manual(values=plot_palette) +
    theme(axis.title.x=element_blank(),
          axis.title.y=element_blank(),
          legend.position="bottom") + 
    labs(title=paste(plot_title))
  
  return(slot_occupancy_heat_map)
}
