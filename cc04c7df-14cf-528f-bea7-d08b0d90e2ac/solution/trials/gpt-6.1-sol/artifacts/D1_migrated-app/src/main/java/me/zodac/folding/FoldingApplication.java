package me.zodac.folding;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication(exclude=DataSourceAutoConfiguration.class)
@EnableAsync
@EnableScheduling
public class FoldingApplication {
    public static void main(String[] args) {
        SpringApplication app = new SpringApplication(FoldingApplication.class);
        org.springframework.core.env.StandardEnvironment environment=new org.springframework.core.env.StandardEnvironment();
        environment.getPropertySources().remove(org.springframework.core.env.StandardEnvironment.SYSTEM_PROPERTIES_PROPERTY_SOURCE_NAME);
        environment.getPropertySources().remove(org.springframework.core.env.StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME);
        environment.getPropertySources().addFirst(new org.springframework.core.env.MapPropertySource("packagedConfiguration", java.util.Map.of("spring.config.location", "classpath:/application.properties")));
        app.setEnvironment(environment);
        app.setAddCommandLineProperties(false);
        app.run(args);
    }
}
