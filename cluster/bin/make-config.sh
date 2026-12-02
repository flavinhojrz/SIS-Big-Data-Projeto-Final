#!/usr/bin/env bash
set -euo pipefail
: "${RUN_DIR:?}" "${MASTER:?}" "${USER:?}"
mkdir -p "$RUN_DIR/conf"
python3 - "$RUN_DIR" "$MASTER" "$USER" <<'PY'
import sys, pathlib, xml.sax.saxutils as x
root, host, user = sys.argv[1:]
conf=pathlib.Path(root)/'conf'
def xml(name, properties):
    lines=['<?xml version="1.0" encoding="UTF-8"?>','<configuration>']
    for k,v in properties.items():
        lines.extend(['  <property>',f'    <name>{x.escape(k)}</name>',f'    <value>{x.escape(str(v))}</value>','  </property>'])
    lines.append('</configuration>')
    (conf/name).write_text('\n'.join(lines)+'\n')
xml('core-site.xml', {
 'fs.defaultFS':f'hdfs://{host}:9000',
 'hadoop.tmp.dir':'/hadoop-shared/hadoop-tmp',
 'hadoop.security.authentication':'simple',
})
xml('hdfs-site.xml', {
 'dfs.replication':'2',
 'dfs.namenode.name.dir':'file:///hadoop-shared/namenode',
 'dfs.datanode.data.dir':'file:///hadoop-local/hdfs',
 'dfs.namenode.rpc-address':f'{host}:9000',
 'dfs.namenode.http-address':f'{host}:9870',
 'dfs.permissions.enabled':'false',
 'dfs.client.use.datanode.hostname':'true',
 'dfs.datanode.use.datanode.hostname':'true',
 'dfs.datanode.address':'0.0.0.0:9866',
 'dfs.datanode.http.address':'0.0.0.0:9864',
 'dfs.datanode.ipc.address':'0.0.0.0:9867',
})
xml('yarn-site.xml', {
 'yarn.resourcemanager.hostname':host,
 'yarn.resourcemanager.address':f'{host}:8032',
 'yarn.resourcemanager.scheduler.address':f'{host}:8030',
 'yarn.resourcemanager.resource-tracker.address':f'{host}:8031',
 'yarn.resourcemanager.admin.address':f'{host}:8033',
 'yarn.resourcemanager.webapp.address':f'{host}:8088',
 'yarn.nodemanager.local-dirs':'/hadoop-local/yarn/local',
 'yarn.nodemanager.log-dirs':'/hadoop-local/yarn/logs',
 'yarn.nodemanager.aux-services':'mapreduce_shuffle',
 'yarn.nodemanager.resource.memory-mb':'4096',
 'yarn.nodemanager.resource.cpu-vcores':'2',
 'yarn.scheduler.minimum-allocation-mb':'512',
 'yarn.scheduler.maximum-allocation-mb':'4096',
 'yarn.nodemanager.pmem-check-enabled':'false',
 'yarn.nodemanager.vmem-check-enabled':'false',
 'yarn.nodemanager.container-executor.class':'org.apache.hadoop.yarn.server.nodemanager.DefaultContainerExecutor',
 'yarn.nodemanager.env-whitelist':'JAVA_HOME,HADOOP_HOME,HADOOP_CONF_DIR,HADOOP_COMMON_HOME,HADOOP_HDFS_HOME,HADOOP_MAPRED_HOME,HADOOP_YARN_HOME,PATH,LD_LIBRARY_PATH,PYTHONPATH',
})
xml('capacity-scheduler.xml', {
 'yarn.scheduler.capacity.root.queues':'default',
 'yarn.scheduler.capacity.root.default.capacity':'100',
 'yarn.scheduler.capacity.root.default.maximum-capacity':'100',
 'yarn.scheduler.capacity.root.default.state':'RUNNING',
 'yarn.scheduler.capacity.root.default.acl_submit_applications':'*',
 'yarn.scheduler.capacity.root.default.user-limit-factor':'1'
})
xml('mapred-site.xml', {
 'mapreduce.framework.name':'yarn',
 'mapreduce.application.classpath':'$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/*:$HADOOP_MAPRED_HOME/share/hadoop/mapreduce/lib/*',
 'mapreduce.map.memory.mb':'1024',
 'mapreduce.reduce.memory.mb':'1024',
 'yarn.app.mapreduce.am.resource.mb':'1024',
 'mapreduce.jobhistory.address':f'{host}:10020',
 'mapreduce.jobhistory.webapp.address':f'{host}:19888',
})
(conf/'hadoop-env.sh').write_text('export JAVA_HOME=/opt/java/openjdk\nexport HADOOP_HOME=/opt/hadoop\nexport HADOOP_CONF_DIR=/etc/hadoop-runtime\nexport HADOOP_LOG_DIR=/hadoop-shared/logs\nexport HADOOP_PID_DIR=/hadoop-shared/pids\nexport HADOOP_IDENT_STRING=${USER:-hadoop}\n')
# Because HADOOP_CONF_DIR replaces Hadoop's built-in conf directory, provide log4j config too.
(conf/'log4j.properties').write_text('''log4j.rootLogger=INFO,console\nlog4j.appender.console=org.apache.log4j.ConsoleAppender\nlog4j.appender.console.target=System.err\nlog4j.appender.console.layout=org.apache.log4j.PatternLayout\nlog4j.appender.console.layout.ConversionPattern=%d{ISO8601} %p %c{2}: %m%n\n''')
PY
